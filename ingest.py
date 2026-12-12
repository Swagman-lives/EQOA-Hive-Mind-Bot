# SPDX-License-Identifier: AGPL-3.0-or-later
"""Load kb/<shared|classic|sandstorm|emu>/**/*.md into the DB as 'official' chunks.

- Each heading (#, ##, ###) starts a new chunk; the heading trail becomes the title.
- Files starting with "_" are skipped.
- Optional license tag near the top of a file:  <!-- license: CC-BY-SA-4.0 -->
- HTML comments are not part of the entry text.
- glossary.md (in any server folder): each "A, B = C" line makes those terms search-equivalent.
- Re-running replaces ALL official chunks (community answers are untouched).

Usage: python ingest.py [kb_dir]
"""
import hashlib, os, re, sys
import db

MAX_CHARS = 3000
HEAD = re.compile(r"^(#{1,3})\s+(.*\S)\s*$")
LIC = re.compile(r"<!--\s*license:\s*([^\s>]+)\s*-->", re.I)
COMMENT = re.compile(r"<!--.*?-->", re.S)
ALIAS_LINE = re.compile(r"^\s*(?:[-*+]\s+)?([^=#][^=]*?)\s*=\s*(.+?)\s*$")


def parse_glossary(text):
    groups = []
    for line in COMMENT.sub("", text).splitlines():
        m = ALIAS_LINE.match(line)
        if not m:
            continue
        terms = []
        for side in m.groups():
            side = re.sub(r"\(.*?\)", "", side).replace("*", "").replace("`", "")
            terms += [t.strip() for t in side.split(",") if t.strip()]
        if len(terms) > 1:
            groups.append(terms)
    return groups


def _split_long(title, body):
    if len(body) <= MAX_CHARS:
        yield title, body
        return
    buf, part = "", 1
    for para in re.split(r"\n\s*\n", body):
        if buf and len(buf) + len(para) > MAX_CHARS:
            yield f"{title} (part {part})", buf.strip()
            buf, part = "", part + 1
        buf += para + "\n\n"
    if buf.strip():
        yield (f"{title} (part {part})" if part > 1 else title), buf.strip()


def chunk_markdown(text):
    trail, buf, out = [], [], []

    def flush():
        body = "\n".join(buf).strip()
        if body:
            out.extend(_split_long(" > ".join(trail) or "Untitled", body))
        buf.clear()

    for line in text.splitlines():
        m = HEAD.match(line)
        if m:
            flush()
            lvl = len(m.group(1))
            trail[:] = trail[: lvl - 1] + [m.group(2)]
        else:
            buf.append(line)
    flush()
    return out


def load(kb_dir="kb"):
    rows, groups, digest = [], [], hashlib.sha1()
    for server in ("shared",) + db.SERVERS + (db.LIVE,):
        d = os.path.join(kb_dir, server)
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for fn in sorted(files):
                if not fn.endswith(".md") or fn.startswith("_"):
                    continue
                path = os.path.join(root, fn)
                text = open(path, encoding="utf-8").read()
                digest.update(os.path.relpath(path, kb_dir).replace(os.sep, "/").encode() + b"\0" + text.encode())
                m = LIC.search(text[:1000])
                lic = m.group(1) if m else "unspecified"
                if fn == "glossary.md":
                    groups += parse_glossary(text)
                for title, body in chunk_markdown(COMMENT.sub("", text)):
                    rows.append((server, title, body, os.path.relpath(path, kb_dir), lic))
    db.replace_official(rows)
    db.replace_aliases(groups)
    db.set_meta("kb_files", digest.hexdigest())
    return len(rows)


if __name__ == "__main__":
    db.init()
    n = load(sys.argv[1] if len(sys.argv) > 1 else "kb")
    print(f"ingested {n} official chunks")
