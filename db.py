# SPDX-License-Identifier: AGPL-3.0-or-later
"""SQLite layer for the EQOA Hive Mind KB."""
import json, os, re, sqlite3, time
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone

import sanitize

DB_PATH = os.environ.get("EQOA_DB", "eqoa_hive.db")
SERVERS = ("classic", "sandstorm", "emu")
LIVE = "live"   # kb/live/: guides from the original live game, searched as a fallback on every server
SERVER_LABEL = {"classic": "EQOA Classic", "sandstorm": "Sandstorm", "emu": "EQOA EMU", "shared": "All servers",
                LIVE: "Live era"}


def _env(name, default):
    return int(os.environ.get(name, default))


# ---- tuning (env-overridable) ----
MIN_GUILDS = _env("MIN_GUILDS", 1)          # brigading gate: distinct Discord servers that must have voted
SHARED_EXTRA = _env("SHARED_EXTRA", 2)      # extra weighted net needed for "applies to all servers" answers
REQUIRE_SENIOR = _env("REQUIRE_SENIOR", 1)  # upvotes from Contributor+ needed (waived until the server has any seniors)
CLOSE_MARGIN = _env("CLOSE_MARGIN", 2)      # answers within this many weighted votes of the winner are kept too
REJECT_NET = _env("REJECT_NET", -3)         # pending answers at/below this (3+ voters) are rejected
PULL_NET = _env("PULL_NET", -3)             # promoted answers at/below this are pulled from the KB
DEFAULT_THRESHOLDS = {"emu": (3, 2), "sandstorm": (4, 2), "classic": (4, 2)}  # (weighted net, min voters)

# Earned titles, per game server: (name, promoted answers needed, vote weight)
_cut = [int(x) for x in os.environ.get("TITLE_CUTOFFS", "1,3,8").split(",")]
TITLES = [("newcomer", 0, 1), ("contributor", _cut[0], 1), ("veteran", _cut[1], 2), ("guru", _cut[2], 3)]
TITLE_NAMES = [t[0] for t in TITLES]

STOP = set("""a an the is are was were be been of to in on at for and or but if it its this that these those
what where when who whom how why which do does did can could should would will with from by as about i you we
they he she my your our their me us them there here any some get got have has had not no yes""".split())

SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks(
  id INTEGER PRIMARY KEY,
  server TEXT NOT NULL,             -- classic|sandstorm|emu|shared|live
  title TEXT, body TEXT NOT NULL,
  source TEXT NOT NULL,             -- official|community|patch
  ref TEXT, answer_id INTEGER,
  license TEXT NOT NULL DEFAULT 'unspecified',
  disputed INTEGER NOT NULL DEFAULT 0,
  contested INTEGER NOT NULL DEFAULT 0);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  title, body, content='chunks', content_rowid='id', tokenize='porter unicode61');
CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
  INSERT INTO chunks_fts(rowid,title,body) VALUES(new.id,new.title,new.body); END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
  INSERT INTO chunks_fts(chunks_fts,rowid,title,body) VALUES('delete',old.id,old.title,old.body); END;
CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE OF title, body ON chunks BEGIN
  INSERT INTO chunks_fts(chunks_fts,rowid,title,body) VALUES('delete',old.id,old.title,old.body);
  INSERT INTO chunks_fts(rowid,title,body) VALUES(new.id,new.title,new.body); END;

CREATE TABLE IF NOT EXISTS unknowns(
  id INTEGER PRIMARY KEY, server TEXT NOT NULL, question TEXT NOT NULL,
  asker_id INTEGER, ask_count INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'open',     -- open|answered|merged|closed
  created_at INTEGER NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS unknowns_fts USING fts5(
  question, content='unknowns', content_rowid='id', tokenize='porter unicode61');
CREATE TRIGGER IF NOT EXISTS unknowns_ai AFTER INSERT ON unknowns BEGIN
  INSERT INTO unknowns_fts(rowid,question) VALUES(new.id,new.question); END;
CREATE TRIGGER IF NOT EXISTS unknowns_ad AFTER DELETE ON unknowns BEGIN
  INSERT INTO unknowns_fts(unknowns_fts,rowid,question) VALUES('delete',old.id,old.question); END;
CREATE TABLE IF NOT EXISTS unknown_askers(
  unknown_id INTEGER NOT NULL, user_id INTEGER NOT NULL, PRIMARY KEY(unknown_id, user_id));

CREATE TABLE IF NOT EXISTS answers(
  id INTEGER PRIMARY KEY, unknown_id INTEGER NOT NULL REFERENCES unknowns(id),
  server TEXT NOT NULL,                    -- game server it applies to, or 'shared'
  author_id INTEGER NOT NULL, author_name TEXT, text TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',  -- pending|promoted|rejected
  locked INTEGER NOT NULL DEFAULT 0,       -- owner-forced
  license TEXT NOT NULL DEFAULT 'ODbL-1.0',
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS votes(
  answer_id INTEGER NOT NULL REFERENCES answers(id), voter_id INTEGER NOT NULL,
  guild_id INTEGER NOT NULL, value INTEGER NOT NULL, created_at INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(answer_id, voter_id));

CREATE TABLE IF NOT EXISTS config(
  guild_id INTEGER NOT NULL,
  scope TEXT NOT NULL,                     -- guild|servers|ask
  key TEXT NOT NULL, server TEXT NOT NULL,
  PRIMARY KEY(guild_id, scope, key));
CREATE TABLE IF NOT EXISTS thresholds(server TEXT PRIMARY KEY, net INTEGER NOT NULL, voters INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS grants(
  user_id INTEGER NOT NULL, server TEXT NOT NULL, title TEXT NOT NULL, PRIMARY KEY(user_id, server));
CREATE TABLE IF NOT EXISTS queue_subs(guild_id INTEGER PRIMARY KEY, channel_id INTEGER NOT NULL, servers TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS queue_posts(
  unknown_id INTEGER NOT NULL, guild_id INTEGER NOT NULL, channel_id INTEGER NOT NULL,
  message_id INTEGER NOT NULL, thread_id INTEGER, PRIMARY KEY(unknown_id, guild_id));
CREATE TABLE IF NOT EXISTS replies(
  id INTEGER PRIMARY KEY, guild_id INTEGER NOT NULL, server TEXT NOT NULL,
  question TEXT NOT NULL,
  sources TEXT NOT NULL,                   -- JSON
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS feedback(
  reply_id INTEGER NOT NULL, voter_id INTEGER NOT NULL, value INTEGER NOT NULL, reason TEXT,
  created_at INTEGER NOT NULL, PRIMARY KEY(reply_id, voter_id));
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY, guild_id INTEGER NOT NULL, channel_id INTEGER NOT NULL,
  message_id INTEGER,
  user_id INTEGER NOT NULL, user_name TEXT,
  text TEXT NOT NULL,
  server TEXT,
  replied_to TEXT,
  interaction_token TEXT,
  status TEXT NOT NULL,                    -- picking | waiting | running | sending
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS spend_carry(value REAL NOT NULL);
CREATE TABLE IF NOT EXISTS aliases(term TEXT NOT NULL, grp INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews(
  id INTEGER PRIMARY KEY, batch_id TEXT, status TEXT NOT NULL, since INTEGER NOT NULL, created_at INTEGER NOT NULL,
  requests TEXT NOT NULL, last_reply INTEGER NOT NULL DEFAULT 0, last_unknown INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS review_findings(
  id INTEGER PRIMARY KEY, review_id INTEGER NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS patches(
  id INTEGER PRIMARY KEY, server TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS usage(day TEXT NOT NULL, guild_id INTEGER NOT NULL, tokens INTEGER NOT NULL,
  PRIMARY KEY(day, guild_id));
"""


def _con():
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def q(sql, args=(), one=False, write=False, rowcount=False):
    with closing(_con()) as c:
        cur = c.execute(sql, args)
        if write:
            c.commit()
            return cur.rowcount if rowcount else cur.lastrowid
        return cur.fetchone() if one else cur.fetchall()


def init():
    d = os.path.dirname(os.path.abspath(DB_PATH))
    os.makedirs(d, exist_ok=True)
    with closing(_con()) as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        for s, (n, v) in DEFAULT_THRESHOLDS.items():
            c.execute("INSERT OR IGNORE INTO thresholds VALUES(?,?,?)", (s, n, v))
        _migrate(c)
        c.commit()


MIGRATIONS = {  # table -> {column: definition}
    "queue_subs": {"paused": "TEXT", "subscribed_at": "INTEGER NOT NULL DEFAULT 0", "notified": "INTEGER NOT NULL DEFAULT 0"},
    "queue_posts": {"gone": "INTEGER NOT NULL DEFAULT 0", "render_hash": "TEXT"},
    "unknowns": {"merged_into": "INTEGER", "closed_note": "TEXT"},
    "usage": {"cost_usd": "REAL NOT NULL DEFAULT 0", "calls": "INTEGER NOT NULL DEFAULT 0",
              "input": "INTEGER NOT NULL DEFAULT 0", "output": "INTEGER NOT NULL DEFAULT 0",
              "cache_write": "INTEGER NOT NULL DEFAULT 0", "cache_read": "INTEGER NOT NULL DEFAULT 0"},
    "jobs": {"reply": "TEXT", "sent": "INTEGER NOT NULL DEFAULT 0"},
    "answers": {"outdated_by": "INTEGER"},
    "replies": {"answer": "TEXT"},
    "reviews": {"kind": "TEXT NOT NULL DEFAULT 'nightly'"},
}


def _migrate(c):
    for table, cols in MIGRATIONS.items():
        have = {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
        for col, ddl in cols.items():
            if col not in have:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


# ---------------- config / server resolution ----------------
def known_guild_ids():
    """Every Discord with settings: its channels or a queue."""
    return [r[0] for r in q("SELECT guild_id FROM config UNION SELECT guild_id FROM queue_subs")]


def set_config(guild_id, scope, key, server):
    q("INSERT INTO config VALUES(?,?,?,?) ON CONFLICT(guild_id,scope,key) DO UPDATE SET server=excluded.server",
      (guild_id, scope, str(key), server), write=True)


def clear_config(guild_id, scope, key):
    q("DELETE FROM config WHERE guild_id=? AND scope=? AND key=?", (guild_id, scope, str(key)), write=True)


def set_guild_servers(guild_id, servers):
    servers = [s for s in SERVERS if s in servers]
    set_config(guild_id, "servers", "", ",".join(servers))
    if len(servers) == 1:
        set_config(guild_id, "guild", "", servers[0])
    else:
        clear_config(guild_id, "guild", "")
    q("UPDATE queue_subs SET servers=? WHERE guild_id=?", (",".join(servers), guild_id), write=True)
    return servers


def get_guild_servers(guild_id):
    r = q("SELECT server FROM config WHERE guild_id=? AND scope='servers' AND key=''", (guild_id or 0,), one=True)
    if r and r["server"]:
        return r["server"].split(",")
    d = q("SELECT server FROM config WHERE guild_id=? AND scope='guild' AND key=''", (guild_id or 0,), one=True)
    return [d["server"]] if d else []


def resolve_server(guild_id, *_ignored):
    """The Discord's server if it has exactly one, else None."""
    r = q("SELECT server FROM config WHERE guild_id=? AND scope='guild' AND key=''", (guild_id or 0,), one=True)
    return r["server"] if r else None


def set_ask_channel(guild_id, channel_id):
    set_config(guild_id, "ask", "", str(channel_id))


def get_ask_channel(guild_id):
    r = q("SELECT server FROM config WHERE guild_id=? AND scope='ask' AND key=''", (guild_id or 0,), one=True)
    return int(r["server"]) if r else None


# ---------------- KB ingest + retrieval ----------------
def replace_official(chunks):
    """chunks: iterable of (server, title, body, ref, license)."""
    with closing(_con()) as c:
        c.execute("DELETE FROM chunks WHERE source='official'")
        c.executemany("INSERT INTO chunks(server,title,body,source,ref,license) VALUES(?,?,?,'official',?,?)",
                      list(chunks))
        c.commit()


_alias_cache, _alias_at = None, 0.0


def _words(s):
    return re.findall(r"[a-z0-9]+", s.lower())


def replace_aliases(groups):
    global _alias_cache
    with closing(_con()) as c:
        c.execute("DELETE FROM aliases")
        c.executemany("INSERT INTO aliases(term,grp) VALUES(?,?)",
                      [(" ".join(_words(t)), i) for i, g in enumerate(groups) for t in g if _words(t)])
        c.commit()
    _alias_cache = None


def alias_groups():
    global _alias_cache, _alias_at
    if _alias_cache is None or time.time() - _alias_at > 60:
        _alias_at = time.time()
        groups = defaultdict(list)
        for r in q("SELECT term, grp FROM aliases ORDER BY rowid"):
            if r["term"] not in groups[r["grp"]]:
                groups[r["grp"]].append(r["term"])
        _alias_cache = [g for g in groups.values() if len(g) > 1]
    return _alias_cache


def expand_aliases(text):
    padded = " " + " ".join(_words(text)) + " "
    extra = []
    for g in alias_groups():
        if any(f" {t} " in padded for t in g):
            extra += [t for t in g if f" {t} " not in padded and t not in extra]
    return extra


def _fts_query(text):
    toks = [t for t in _words(text) if t not in STOP and len(t) > 1]
    terms = [f'"{t}"' for t in toks[:12]] + [f'"{t}"' for t in expand_aliases(text)[:8]]
    return " OR ".join(terms)


def search(query, server, compare=False, limit=6, live=0):
    """Entries for this server plus shared ones (every server in compare mode), then up to `live` live-era entries
    that match the query's words (_live)."""
    m = _fts_query(query)
    if not m:
        return []
    toks = [f'"{t}"' for t in _words(query) if t not in STOP and len(t) > 1][:12]
    want = limit * 2 if compare else limit
    rows = _search(" AND ".join(toks), server, compare, limit) if len(toks) > 1 else []
    if len(rows) < want:
        seen = {r["id"] for r in rows}
        rows += [r for r in _search(m, server, compare, limit) if r["id"] not in seen][:want - len(rows)]
    if live and toks:
        rows += _live(toks, live)
    return rows


def _live(toks, live):
    """Live-era entries with every query word first; for fewer than `live` of those, ones holding at least half the
    words (and at least two), a word counting when its first five letters appear, so "shut down" finds "shutdown"."""
    rows = q(_BASE + "AND c.server=? ORDER BY r LIMIT ?", (" AND ".join(toks), LIVE, live))
    if len(rows) >= live or len(toks) < 2:
        return rows
    need, seen = max(2, (len(toks) + 1) // 2), {r["id"] for r in rows}
    for r in q(_BASE + "AND c.server=? ORDER BY r LIMIT 30", (" OR ".join(toks), LIVE)):
        text = (r["title"] + " " + r["body"]).lower()
        if r["id"] not in seen and sum(t.strip('"')[:5] in text for t in toks) >= need:
            rows.append(r)
            seen.add(r["id"])
            if len(rows) >= live:
                break
    return rows


_BASE = ("SELECT c.id,c.server,c.title,c.body,c.source,c.disputed,c.contested,c.answer_id,c.ref,"
         "(SELECT p.title FROM answers a JOIN patches p ON p.id=a.outdated_by WHERE a.id=c.answer_id) AS outdated,"
         "bm25(chunks_fts,5.0,1.0) AS r "
         "FROM chunks_fts JOIN chunks c ON c.id=chunks_fts.rowid WHERE chunks_fts MATCH ? ")


def _search(m, server, compare, limit):
    if compare:
        return q(_BASE + "AND c.server<>? ORDER BY r LIMIT ?", (m, LIVE, limit * 2))
    return q(_BASE + "AND c.server IN (?, 'shared') ORDER BY r LIMIT ?", (m, server, limit))


# ---------------- unknowns ----------------
def _tokset(s):
    one = {t: f"~{i}" for i, g in enumerate(alias_groups()) for t in g if " " not in t}
    return {one.get(t, t) for t in _words(s) if t not in STOP and (len(t) > 2 or t in one)}


DUPE_POOL = 50


def similar_open_unknowns(query, server, limit=3):
    m = _fts_query(query)
    if not m:
        return []
    rows = q("SELECT u.id,u.question,u.ask_count FROM unknowns_fts JOIN unknowns u ON u.id=unknowns_fts.rowid "
             "WHERE unknowns_fts MATCH ? AND u.status='open' AND u.server=? ORDER BY bm25(unknowns_fts) LIMIT ?",
             (m, server, DUPE_POOL))
    want = _tokset(query)

    def overlap(r):
        have = _tokset(r["question"])
        return len(want & have) / len(want | have) if want and have else 0.0
    ranked = sorted(enumerate(rows), key=lambda x: (-overlap(x[1]), x[0]))
    return [r for _, r in ranked[:limit]]


def add_or_bump_unknown(server, question, asker_id, duplicate_of=None):
    """Returns (unknown_id, created, count_changed)."""
    question = sanitize.clean_text(question, 300) or "(unclear question)"
    uid, created = None, False
    if duplicate_of:
        r = q("SELECT id FROM unknowns WHERE id=? AND server=? AND status='open'", (duplicate_of, server), one=True)
        uid = r["id"] if r else None
    if uid is None:
        new = _tokset(question)
        for r in q("SELECT id,question FROM unknowns WHERE server=? AND status='open'", (server,)):
            other = _tokset(r["question"])
            if new and other and len(new & other) / len(new | other) >= 0.8:
                uid = r["id"]
                break
    if uid is None:
        uid = q("INSERT INTO unknowns(server,question,asker_id,ask_count,created_at) VALUES(?,?,?,0,?)",
                (server, question[:300], asker_id, int(time.time())), write=True)
        created = True
    with closing(_con()) as c:
        added = c.execute("INSERT OR IGNORE INTO unknown_askers(unknown_id,user_id) VALUES(?,?)",
                          (uid, asker_id)).rowcount
        c.execute("UPDATE unknowns SET ask_count=(SELECT COUNT(*) FROM unknown_askers WHERE unknown_id=?) WHERE id=?",
                  (uid, uid))
        c.commit()
    return uid, created, bool(added)


def merge_unknowns(src, dst):
    """Returns an error string, or None on success."""
    a, b = get_unknown(src), get_unknown(dst)
    if not a or not b:
        return "No question with that id."
    if src == dst:
        return "Those are the same question."
    if a["server"] != b["server"]:
        return "Those questions are for different game servers."
    if a["status"] == "merged" or b["status"] == "merged":
        return "One of those was already merged."
    with closing(_con()) as c:
        c.execute("INSERT OR IGNORE INTO unknown_askers(unknown_id,user_id) SELECT ?, user_id FROM unknown_askers "
                  "WHERE unknown_id=?", (dst, src))
        c.execute("UPDATE answers SET unknown_id=? WHERE unknown_id=?", (dst, src))
        c.execute("UPDATE chunks SET title=? WHERE answer_id IN (SELECT id FROM answers WHERE unknown_id=?)",
                  (b["question"], dst))
        c.execute("UPDATE unknowns SET ask_count=(SELECT COUNT(*) FROM unknown_askers WHERE unknown_id=?) WHERE id=?",
                  (dst, dst))
        c.execute("UPDATE unknowns SET status='merged', merged_into=? WHERE id=?", (dst, src))
        c.commit()
    resolve(dst)
    return None


def top_unknowns(server, limit=10):
    return q("SELECT * FROM unknowns WHERE status='open' AND server=? "
             "ORDER BY ask_count DESC, created_at DESC LIMIT ?", (server, limit))


def get_unknown(uid):
    return q("SELECT * FROM unknowns WHERE id=?", (uid,), one=True)


# ---------------- titles ----------------
def _earned_count(user_id, server):
    return q("SELECT COUNT(*) n FROM answers a JOIN unknowns u ON u.id=a.unknown_id "
             "WHERE a.author_id=? AND a.status='promoted' AND u.server=?", (user_id, server), one=True)["n"]


def title_for(user_id, server):
    n = _earned_count(user_id, server)
    earned = max((t[0] for t in TITLES if n >= t[1]), key=TITLE_NAMES.index)
    g = q("SELECT title FROM grants WHERE user_id=? AND server=?", (user_id, server), one=True)
    if g and TITLE_NAMES.index(g["title"]) > TITLE_NAMES.index(earned):
        return g["title"]
    return earned


def credit(user_id, server):
    return _earned_count(user_id, server)


def weight_of(title):
    return next(t[2] for t in TITLES if t[0] == title)


def grant_title(user_id, server, title):
    q("INSERT INTO grants VALUES(?,?,?) ON CONFLICT(user_id,server) DO UPDATE SET title=excluded.title",
      (user_id, server, title), write=True)


def revoke_grant(user_id, server):
    q("DELETE FROM grants WHERE user_id=? AND server=?", (user_id, server), write=True)


def seniors(server):
    rows = q("SELECT DISTINCT a.author_id uid FROM answers a JOIN unknowns u ON u.id=a.unknown_id "
             "WHERE a.status='promoted' AND u.server=? "
             "UNION SELECT user_id FROM grants WHERE server=? AND title<>'newcomer'", (server, server))
    return {r["uid"] for r in rows}


def top_authors(server, limit=10):
    return q("SELECT a.author_id uid, COUNT(*) n, "
             "(SELECT author_name FROM answers x WHERE x.author_id=a.author_id ORDER BY x.created_at DESC LIMIT 1) name "
             "FROM answers a JOIN unknowns u ON u.id=a.unknown_id "
             "WHERE a.status='promoted' AND u.server=? GROUP BY a.author_id ORDER BY n DESC LIMIT ?", (server, limit))


# ---------------- thresholds ----------------
def get_threshold(server):
    r = q("SELECT net,voters FROM thresholds WHERE server=?", (server,), one=True)
    return r["net"], r["voters"]


def set_threshold(server, net, voters):
    q("INSERT INTO thresholds VALUES(?,?,?) ON CONFLICT(server) DO UPDATE SET net=excluded.net, voters=excluded.voters",
      (server, net, voters), write=True)


def all_thresholds():
    return q("SELECT * FROM thresholds ORDER BY server")


# ---------------- answers + votes ----------------
def add_answer(unknown_id, author_id, text, applies_all, author_name=None):
    u = get_unknown(unknown_id)
    if not u:
        return None
    text = sanitize.clean_text(text, 1000)
    if len(text) < 3:
        return None
    return q("INSERT INTO answers(unknown_id,server,author_id,author_name,text,created_at) VALUES(?,?,?,?,?,?)",
             (unknown_id, "shared" if applies_all else u["server"], author_id, sanitize.clean_name(author_name),
              text, int(time.time())), write=True)


def answer_by(unknown_id, author_id):
    return q("SELECT * FROM answers WHERE unknown_id=? AND author_id=? ORDER BY id DESC LIMIT 1",
             (unknown_id, author_id), one=True)


def save_answer(unknown_id, author_id, text, applies_all, author_name=None):
    """Returns (answer_id, outcome): new, edited, final (promoted or rejected), or empty."""
    u = get_unknown(unknown_id)
    text = sanitize.clean_text(text, 1000)
    if not u or len(text) < 3:
        return None, "empty"
    server = "shared" if applies_all else u["server"]
    with closing(_con()) as c:
        c.execute("BEGIN IMMEDIATE")
        mine = c.execute("SELECT id, status FROM answers WHERE unknown_id=? AND author_id=? ORDER BY id DESC LIMIT 1",
                         (unknown_id, author_id)).fetchone()
        if mine and mine["status"] != "pending":
            c.rollback()
            return mine["id"], "final"
        if mine:
            c.execute("UPDATE answers SET text=?, server=?, created_at=? WHERE id=?",
                      (text, server, int(time.time()), mine["id"]))
            c.execute("DELETE FROM votes WHERE answer_id=?", (mine["id"],))
            c.commit()
            return mine["id"], "edited"
        aid = c.execute("INSERT INTO answers(unknown_id,server,author_id,author_name,text,created_at) "
                        "VALUES(?,?,?,?,?,?)", (unknown_id, server, author_id, sanitize.clean_name(author_name),
                                                text, int(time.time()))).lastrowid
        c.commit()
        return aid, "new"


def get_answer(aid):
    return q("SELECT a.*, u.question, u.server AS qserver FROM answers a "
             "JOIN unknowns u ON u.id=a.unknown_id WHERE a.id=?", (aid,), one=True)


def answers_for(unknown_id):
    return q("SELECT * FROM answers WHERE unknown_id=? AND status<>'rejected' ORDER BY created_at", (unknown_id,))


def find_answers(text, statuses, limit=25):
    """Answers in the given statuses whose id, question or text matches, newest first (for command autocomplete)."""
    marks = ",".join("?" * len(statuses))
    t = (text or "").strip()
    base = (f"SELECT a.id, a.status, a.text, u.id AS uid, u.question, u.server AS qserver FROM answers a "
            f"JOIN unknowns u ON u.id=a.unknown_id WHERE a.status IN ({marks}) AND ")
    if t.startswith("#") and t[1:].isdigit():
        return q(base + "u.id=? ORDER BY a.created_at DESC LIMIT ?", (*statuses, int(t[1:]), limit))
    if t.isdigit():
        return q(base + "(a.id=? OR u.question LIKE ? OR a.text LIKE ?) ORDER BY a.id=? DESC, a.created_at DESC LIMIT ?",
                 (*statuses, int(t), f"%{t}%", f"%{t}%", int(t), limit))
    like = f"%{t}%"
    return q(base + "(?='' OR u.question LIKE ? OR a.text LIKE ?) ORDER BY a.created_at DESC LIMIT ?",
             (*statuses, t, like, like, limit))


def cast_vote(answer_id, voter_id, guild_id, value, allow_own=False, toggle=False):
    """Returns ok (new vote), changed, same (already voted that way), removed (toggle: same vote again takes it
    back), own or closed."""
    a = get_answer(answer_id)
    if not a or a["status"] == "rejected":
        return "closed"
    if a["author_id"] == voter_id and not allow_own:
        return "own"
    had = q("SELECT value FROM votes WHERE answer_id=? AND voter_id=?", (answer_id, voter_id), one=True)
    if had and had["value"] == value:
        if not toggle:
            return "same"
        q("DELETE FROM votes WHERE answer_id=? AND voter_id=?", (answer_id, voter_id), write=True)
        return "removed"
    q("INSERT INTO votes VALUES(?,?,?,?,?) ON CONFLICT(answer_id,voter_id) "
      "DO UPDATE SET value=excluded.value, guild_id=excluded.guild_id",
      (answer_id, voter_id, guild_id, value, int(time.time())), write=True)
    return "changed" if had else "ok"


def tally(answer_id):
    a = get_answer(answer_id)
    rows = q("SELECT voter_id, guild_id, value FROM votes WHERE answer_id=?", (answer_id,))
    up = down = senior_up = 0
    for r in rows:
        t = title_for(r["voter_id"], a["qserver"])
        w = weight_of(t)
        if r["value"] > 0:
            up += w
            senior_up += t != "newcomer"
        else:
            down += w
    return {"up": up, "down": down, "net": up - down, "voters": len(rows),
            "guilds": len({r["guild_id"] for r in rows}), "senior_up": senior_up}


def needed(answer_id):
    a = get_answer(answer_id)
    net, voters = get_threshold(a["qserver"])
    if a["server"] == "shared":
        net += SHARED_EXTRA
    if not a["locked"] and q("SELECT 1 FROM answers WHERE unknown_id=? AND id!=? AND locked=1 AND status='promoted'",
                             (a["unknown_id"], answer_id), one=True):
        net += CLOSE_MARGIN
    return net, voters


def _qualifies(a, t):
    need_net, need_voters = needed(a["id"])
    if t["net"] < need_net or t["voters"] < need_voters or t["guilds"] < MIN_GUILDS:
        return False
    if REQUIRE_SENIOR and seniors(a["qserver"]) - {a["author_id"]}:
        return t["senior_up"] >= REQUIRE_SENIOR
    return True


def _put_chunk(c, a):
    c.execute("INSERT INTO chunks(server,title,body,source,ref,answer_id,license) VALUES(?,?,?,'community',?,?,?)",
              (a["server"], a["question"], a["text"], f"answer:{a['id']}", a["id"], a["license"]))


def resolve(unknown_id):
    events = []
    rows = answers_for(unknown_id)
    info = {}
    for r in rows:
        a = get_answer(r["id"])
        info[r["id"]] = (a, tally(r["id"]))

    with closing(_con()) as c:
        for aid, (a, t) in list(info.items()):
            if a["locked"]:
                continue
            if a["status"] == "promoted" and t["net"] <= PULL_NET:
                c.execute("DELETE FROM chunks WHERE answer_id=?", (aid,))
                c.execute("UPDATE answers SET status='rejected' WHERE id=?", (aid,))
                events.append((aid, "pulled")); info.pop(aid)
            elif a["status"] == "pending" and t["net"] <= REJECT_NET and t["voters"] >= 3:
                c.execute("UPDATE answers SET status='rejected' WHERE id=?", (aid,))
                events.append((aid, "rejected")); info.pop(aid)

        cands = {aid: v for aid, v in info.items()
                 if v[0]["status"] == "promoted" or _qualifies(v[0], v[1])}
        keep = set()
        picked = {aid for aid, (a, _) in info.items() if a["locked"] and a["status"] == "promoted"}
        if picked:
            keep = picked | {aid for aid, (a, t) in cands.items() if not a["locked"] and _qualifies(a, t)}
        elif cands:
            fresh = {aid: v for aid, v in cands.items() if not v[0]["outdated_by"]} or cands
            top = max(v[1]["net"] for v in fresh.values())
            keep = {aid for aid, (a, t) in cands.items()
                    if a["locked"] or (aid in fresh and top - t["net"] <= CLOSE_MARGIN)}
        if cands:
            for aid, (a, t) in cands.items():
                if aid in keep and a["status"] == "pending":
                    _put_chunk(c, a)
                    c.execute("UPDATE answers SET status='promoted' WHERE id=?", (aid,))
                    events.append((aid, "promoted"))
                elif aid not in keep and a["status"] == "promoted":
                    c.execute("DELETE FROM chunks WHERE answer_id=?", (aid,))
                    c.execute("UPDATE answers SET status='pending' WHERE id=?", (aid,))
                    events.append((aid, "outvoted"))
        contested = 1 if len(keep - picked) and len(keep) > 1 else 0
        for aid in keep:
            t = cands[aid][1]
            disputed = 1 if (t["net"] < 0 if cands[aid][0]["locked"] else t["net"] <= 0) else 0
            old = c.execute("SELECT disputed FROM chunks WHERE answer_id=?", (aid,)).fetchone()
            if old and old[0] != disputed:
                events.append((aid, "disputed" if disputed else "undisputed"))
            c.execute("UPDATE chunks SET disputed=?, contested=? WHERE answer_id=?", (disputed, contested, aid))
        current = [aid for aid in keep if not cands[aid][0]["outdated_by"]]
        c.execute("UPDATE unknowns SET status=? WHERE id=? AND status IN ('open','answered')",
                  ("answered" if current else "open", unknown_id))
        c.commit()
    return events


def evaluate(answer_id):
    a = get_answer(answer_id)
    return resolve(a["unknown_id"]) if a else []


def force_promote(answer_id):
    a = get_answer(answer_id)
    if not a:
        return False
    with closing(_con()) as c:
        if a["status"] != "promoted":
            _put_chunk(c, a)
        c.execute("UPDATE answers SET status='promoted', locked=1 WHERE id=?", (answer_id,))
        c.commit()
    resolve(a["unknown_id"])
    return True


def force_reject(answer_id):
    a = get_answer(answer_id)
    if not a:
        return False
    with closing(_con()) as c:
        c.execute("DELETE FROM chunks WHERE answer_id=?", (answer_id,))
        c.execute("UPDATE answers SET status='rejected', locked=0 WHERE id=?", (answer_id,))
        c.commit()
    resolve(a["unknown_id"])
    return True


# ---------------- patch notes ----------------
def add_patch(server, title, body, chunks):
    with closing(_con()) as c:
        pid = c.execute("INSERT INTO patches(server,title,body,created_at) VALUES(?,?,?,?)",
                        (server, title, body, int(time.time()))).lastrowid
        c.executemany("INSERT INTO chunks(server,title,body,source,ref,license) VALUES(?,?,?,'patch',?,'unspecified')",
                      [(server, t, b, f"patch:{pid}") for t, b in chunks])
        c.commit()
    return pid


def get_patch(patch_id):
    return q("SELECT * FROM patches WHERE id=?", (patch_id,), one=True)


def list_patches(limit=15):
    return q("SELECT p.*, (SELECT COUNT(*) FROM answers a WHERE a.outdated_by=p.id) AS flagged "
             "FROM patches p ORDER BY p.id DESC LIMIT ?", (limit,))


def patch_candidates(server, texts, per_text=8, limit=25):
    seen, out = set(), []
    for text in texts:
        m = _fts_query(text)
        if not m:
            continue
        rows = q("SELECT c.id,c.title,c.body,c.answer_id FROM chunks_fts JOIN chunks c ON c.id=chunks_fts.rowid "
                 "JOIN answers a ON a.id=c.answer_id "
                 "WHERE chunks_fts MATCH ? AND c.source='community' AND c.server IN (?, 'shared') "
                 "AND a.outdated_by IS NULL ORDER BY bm25(chunks_fts,5.0,1.0) LIMIT ?", (m, server, per_text))
        for r in rows:
            if r["answer_id"] not in seen:
                seen.add(r["answer_id"])
                out.append(r)
    return out[:limit]


def flag_outdated(answer_id, patch_id):
    q("UPDATE answers SET outdated_by=? WHERE id=?", (patch_id, answer_id), write=True)


def unflag_answer(answer_id):
    a = get_answer(answer_id)
    if not a or not a["outdated_by"]:
        return None
    q("UPDATE answers SET outdated_by=NULL WHERE id=?", (answer_id,), write=True)
    return a["unknown_id"]


def remove_patch(patch_id):
    uids = [r["unknown_id"] for r in q("SELECT unknown_id FROM answers WHERE outdated_by=?", (patch_id,))]
    with closing(_con()) as c:
        n = c.execute("DELETE FROM patches WHERE id=?", (patch_id,)).rowcount
        c.execute("DELETE FROM chunks WHERE source='patch' AND ref=?", (f"patch:{patch_id}",))
        c.execute("UPDATE answers SET outdated_by=NULL WHERE outdated_by=?", (patch_id,))
        c.commit()
    return bool(n), sorted(set(uids))


# ---------------- nightly review ----------------
def add_review(status, since, requests, batch_id=None, last_reply=0, last_unknown=0, kind="nightly"):
    return q("INSERT INTO reviews(batch_id,status,since,created_at,requests,last_reply,last_unknown,kind) "
             "VALUES(?,?,?,?,?,?,?,?)", (batch_id, status, since, int(time.time()), json.dumps(requests),
                                         last_reply, last_unknown, kind), write=True)


def get_meta(key):
    r = q("SELECT value FROM meta WHERE key=?", (key,), one=True)
    return r["value"] if r else None


def set_meta(key, value):
    q("INSERT INTO meta VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value), write=True)


def kb_fingerprint():
    """Changes whenever the KB's content does: the official files (hashed by ingest) or the promoted answers."""
    r = q("SELECT COUNT(*) n, COALESCE(MAX(id),0) m FROM answers WHERE status='promoted'", one=True)
    return f"{get_meta('kb_files') or ''}:{r['n']}:{r['m']}"


def all_open_unknowns():
    return q("SELECT * FROM unknowns WHERE status='open' ORDER BY id")


def max_ids():
    r = q("SELECT (SELECT COALESCE(MAX(id),0) FROM replies) r, (SELECT COALESCE(MAX(id),0) FROM unknowns) u", one=True)
    return r["r"], r["u"]


def set_review(review_id, status):
    q("UPDATE reviews SET status=? WHERE id=?", (status, review_id), write=True)


def submitted_reviews(kind=None):
    if kind:
        return q("SELECT * FROM reviews WHERE status='submitted' AND kind=? ORDER BY id", (kind,))
    return q("SELECT * FROM reviews WHERE status='submitted' ORDER BY id")


def last_review():
    return q("SELECT * FROM reviews WHERE status IN ('submitted','done') AND kind='nightly' ORDER BY id DESC LIMIT 1",
             one=True)


def replies_to_review(after_id, upto_id, since=0, limit=200):
    return q("SELECT * FROM replies WHERE id>? AND id<=? AND created_at>=? AND answer IS NOT NULL ORDER BY id LIMIT ?",
             (after_id, upto_id, since, limit))


def open_unknowns(server, after_id=0, upto_id=None, since=0, limit=300):
    return q("SELECT * FROM unknowns WHERE server=? AND status='open' AND id>? AND id<=? AND created_at>=? "
             "ORDER BY id DESC LIMIT ?", (server, after_id, upto_id if upto_id is not None else 1 << 62, since, limit))


def source_text(src):
    if src.get("answer_id"):
        r = q("SELECT body FROM chunks WHERE answer_id=?", (src["answer_id"],), one=True)
    else:
        r = q("SELECT body FROM chunks WHERE ref=? AND title=?", (src.get("ref"), src.get("title")), one=True)
    return r["body"] if r else None


def add_finding(review_id, kind, data):
    return q("INSERT INTO review_findings(review_id,kind,data,created_at) VALUES(?,?,?,?)",
             (review_id, kind, json.dumps(data), int(time.time())), write=True)


def get_finding(finding_id):
    r = q("SELECT * FROM review_findings WHERE id=?", (finding_id,), one=True)
    if not r:
        return None
    r = dict(r)
    r["data"] = json.loads(r["data"])
    return r


def set_finding(finding_id, status):
    q("UPDATE review_findings SET status=? WHERE id=?", (status, finding_id), write=True)


def findings_for(review_id):
    return [get_finding(r["id"]) for r in q("SELECT id FROM review_findings WHERE review_id=? ORDER BY id",
                                            (review_id,))]


def reported(kind, all_status=False, waiting_only=False):
    cond = "" if all_status else " AND status='open'" if waiting_only else " AND status IN ('open','dismissed')"
    return [json.loads(r["data"]) for r in q(f"SELECT data FROM review_findings WHERE kind=?{cond}", (kind,))]


def clearable_ids(server=None):
    """Open questions (on one server, or all), plus the duplicates merged into them."""
    cond, args = ("AND server=?", (server,)) if server else ("", ())
    ids = [r["id"] for r in q(f"SELECT id FROM unknowns WHERE status='open' {cond}", args)]
    if ids:
        marks = ",".join("?" * len(ids))
        ids += [r["id"] for r in q(f"SELECT id FROM unknowns WHERE status='merged' AND merged_into IN ({marks})", ids)]
    return ids


def clear_questions(ids):
    """Delete questions with their askers, answers, votes and queue-post records, and dismiss review findings about
    them. Returns the queue-post records, so their Discord posts can be deleted too."""
    if not ids:
        return []
    marks = ",".join("?" * len(ids))
    posts = q(f"SELECT * FROM queue_posts WHERE unknown_id IN ({marks})", ids)
    gone = set(ids)
    with closing(_con()) as c:
        c.execute(f"DELETE FROM votes WHERE answer_id IN (SELECT id FROM answers WHERE unknown_id IN ({marks}))", ids)
        for table, col in (("answers", "unknown_id"), ("unknown_askers", "unknown_id"),
                           ("queue_posts", "unknown_id"), ("unknowns", "id")):
            c.execute(f"DELETE FROM {table} WHERE {col} IN ({marks})", ids)
        for r in c.execute("SELECT id, kind, data FROM review_findings WHERE status='open' "
                           "AND kind IN ('duplicates','answerable')").fetchall():
            d = json.loads(r[2])
            if gone & {d.get("keep"), d.get("question"), *(d.get("merge") or [])}:
                c.execute("UPDATE review_findings SET status='dismissed' WHERE id=?", (r[0],))
        c.commit()
    return posts


def close_unknown(unknown_id, note):
    return q("UPDATE unknowns SET status='closed', closed_note=? WHERE id=? AND status='open'",
             (sanitize.clean_text(note, 500), unknown_id), write=True, rowcount=True)


def reopen_unknown(unknown_id):
    n = q("UPDATE unknowns SET status='open', closed_note=NULL WHERE id=? AND status='closed'", (unknown_id,),
          write=True, rowcount=True)
    if n:
        resolve(unknown_id)
    return n


# ---------------- queue mirroring ----------------
def set_queue_sub(guild_id, channel_id, servers):
    q("INSERT INTO queue_subs(guild_id,channel_id,servers,paused,subscribed_at,notified) VALUES(?,?,?,NULL,?,0) "
      "ON CONFLICT(guild_id) DO UPDATE SET servers=excluded.servers, paused=NULL, notified=0, "
      "subscribed_at=CASE WHEN channel_id=excluded.channel_id THEN subscribed_at ELSE excluded.subscribed_at END, "
      "channel_id=excluded.channel_id",
      (guild_id, channel_id, ",".join(servers), int(time.time())), write=True)


def remove_queue_sub(guild_id):
    q("DELETE FROM queue_subs WHERE guild_id=?", (guild_id,), write=True)


def get_queue_sub(guild_id):
    return q("SELECT * FROM queue_subs WHERE guild_id=?", (guild_id,), one=True)


def all_subs():
    return q("SELECT * FROM queue_subs")


def subs_for(server):
    return [r for r in q("SELECT * FROM queue_subs WHERE paused IS NULL") if server in r["servers"].split(",")]


def pause_sub(guild_id, reason):
    """True if this call paused it."""
    with closing(_con()) as c:
        n = c.execute("UPDATE queue_subs SET paused=? WHERE guild_id=? AND paused IS NULL", (reason, guild_id)).rowcount
        c.commit()
    return bool(n)


def resume_sub(guild_id):
    q("UPDATE queue_subs SET paused=NULL, notified=0 WHERE guild_id=?", (guild_id,), write=True)


def mark_notified(guild_id):
    q("UPDATE queue_subs SET notified=1 WHERE guild_id=?", (guild_id,), write=True)


def add_queue_post(unknown_id, guild_id, channel_id, message_id, thread_id, render_hash=None):
    q("INSERT OR REPLACE INTO queue_posts(unknown_id,guild_id,channel_id,message_id,thread_id,gone,render_hash) "
      "VALUES(?,?,?,?,?,0,?)", (unknown_id, guild_id, channel_id, message_id, thread_id, render_hash), write=True)


def set_post_hash(unknown_id, guild_id, render_hash):
    q("UPDATE queue_posts SET render_hash=? WHERE unknown_id=? AND guild_id=?",
      (render_hash, unknown_id, guild_id), write=True)


def posts_for(unknown_id):
    return q("SELECT p.* FROM queue_posts p JOIN queue_subs s ON s.guild_id=p.guild_id "
             "WHERE p.unknown_id=? AND p.gone=0 AND s.paused IS NULL", (unknown_id,))


def live_post_uids():
    return [r["unknown_id"] for r in q("SELECT DISTINCT unknown_id FROM queue_posts WHERE gone=0")]


def post_uids_for_guild(guild_id):
    return [r["unknown_id"] for r in q("SELECT unknown_id FROM queue_posts WHERE guild_id=? AND gone=0", (guild_id,))]


def post_in_guild(unknown_id, guild_id):
    return q("SELECT * FROM queue_posts WHERE unknown_id=? AND guild_id=? AND gone=0", (unknown_id, guild_id), one=True)


def has_post(unknown_id, guild_id):
    return bool(q("SELECT 1 FROM queue_posts WHERE unknown_id=? AND guild_id=?", (unknown_id, guild_id), one=True))


def mark_post_gone(unknown_id, guild_id):
    q("UPDATE queue_posts SET gone=1 WHERE unknown_id=? AND guild_id=?", (unknown_id, guild_id), write=True)


def drop_posts_for_guild(guild_id):
    q("DELETE FROM queue_posts WHERE guild_id=?", (guild_id,), write=True)


def guild_posts(guild_id):
    return q("SELECT * FROM queue_posts WHERE guild_id=? AND gone=0", (guild_id,))


def drop_post(unknown_id, guild_id):
    q("DELETE FROM queue_posts WHERE unknown_id=? AND guild_id=?", (unknown_id, guild_id), write=True)


def missing_posts(sub, limit=10):
    servers = sub["servers"].split(",")
    marks = ",".join("?" * len(servers))
    return [r["id"] for r in q(
        f"SELECT u.id FROM unknowns u WHERE u.status='open' AND u.server IN ({marks}) AND u.created_at>=? "
        f"AND NOT EXISTS (SELECT 1 FROM queue_posts p WHERE p.unknown_id=u.id AND p.guild_id=?) "
        f"ORDER BY u.ask_count DESC, u.created_at LIMIT ?", (*servers, sub["subscribed_at"], sub["guild_id"], limit))]


# ---------------- question jobs (the persistent wait line) ----------------
PICK_EXPIRE_SECONDS = 24 * 3600   # a question waiting for its server button is kept this long


def add_job(guild_id, channel_id, message_id, user_id, user_name, text, server, replied_to, interaction_token,
            status="waiting"):
    return q("INSERT INTO jobs(guild_id,channel_id,message_id,user_id,user_name,text,server,replied_to,"
             "interaction_token,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
             (guild_id or 0, channel_id, message_id, user_id, sanitize.clean_name(user_name), text[:4000], server,
              (replied_to or "")[:2000] or None, interaction_token, status, int(time.time())), write=True)


def get_job(job_id):
    return q("SELECT * FROM jobs WHERE id=?", (job_id,), one=True)


def set_job(job_id, **fields):
    cols = ", ".join(f"{k}=?" for k in fields)
    q(f"UPDATE jobs SET {cols} WHERE id=?", (*fields.values(), job_id), write=True)


def finish_job(job_id):
    q("DELETE FROM jobs WHERE id=?", (job_id,), write=True)


def count_jobs(statuses=("waiting", "running")):
    marks = ",".join("?" * len(statuses))
    return q(f"SELECT COUNT(*) n FROM jobs WHERE status IN ({marks})", tuple(statuses), one=True)["n"]


def unfinished_jobs():
    return q("SELECT * FROM jobs WHERE status IN ('waiting','running','sending') ORDER BY id")


def expire_picks(max_age=PICK_EXPIRE_SECONDS):
    return q("DELETE FROM jobs WHERE status='picking' AND created_at<?", (int(time.time()) - max_age,), write=True)


# ---------------- ratings on the bot's answers ----------------
def add_reply(guild_id, server, question, sources, answer=None):
    keep = [{"source": r["source"], "answer_id": r["answer_id"], "title": r["title"], "ref": r["ref"],
             "server": r["server"]} for r in sources]
    return q("INSERT INTO replies(guild_id,server,question,sources,created_at,answer) VALUES(?,?,?,?,?,?)",
             (guild_id or 0, server or "", sanitize.clean_text(question, 300), json.dumps(keep), int(time.time()),
              answer), write=True)


def get_reply(reply_id):
    r = q("SELECT * FROM replies WHERE id=?", (reply_id,), one=True)
    if not r:
        return None
    d = dict(r)
    d["sources"] = json.loads(d["sources"])
    return d


def set_feedback(reply_id, voter_id, value, reason=None):
    q("INSERT INTO feedback VALUES(?,?,?,?,?) ON CONFLICT(reply_id,voter_id) DO UPDATE SET value=excluded.value, "
      "reason=excluded.reason, created_at=excluded.created_at",
      (reply_id, voter_id, value, reason, int(time.time())), write=True)


def feedback_counts(reply_id):
    r = q("SELECT COALESCE(SUM(value>0),0) up, COALESCE(SUM(value<0),0) down FROM feedback WHERE reply_id=?",
          (reply_id,), one=True)
    return dict(r)


def forget_guild(guild_id):
    """Wipe one Discord's settings. Learned data stays, and so does the record of the queue threads already posted
    there (they stay in the Discord), so re-inviting the bot doesn't post them again."""
    with closing(_con()) as c:
        n = 0
        c.execute("INSERT INTO spend_carry SELECT COALESCE(SUM(cost_usd),0) FROM usage WHERE guild_id=?", (guild_id,))
        for table in ("config", "queue_subs", "usage", "jobs"):
            n += c.execute(f"DELETE FROM {table} WHERE guild_id=?", (guild_id,)).rowcount
        c.commit()
    return n


def known_guild_ids():
    rows = q("SELECT guild_id FROM config UNION SELECT guild_id FROM queue_subs UNION SELECT guild_id FROM usage")
    return {r["guild_id"] for r in rows if r["guild_id"]}


# ---------------- usage / cost cap ----------------
def _today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def add_usage(guild_id, tokens, cost_usd=0.0, parts=(0, 0, 0, 0)):
    q("INSERT INTO usage(day,guild_id,tokens,cost_usd,calls,input,output,cache_write,cache_read) "
      "VALUES(?,?,?,?,1,?,?,?,?) ON CONFLICT(day,guild_id) DO UPDATE SET tokens=tokens+excluded.tokens, "
      "cost_usd=cost_usd+excluded.cost_usd, calls=calls+1, input=input+excluded.input, "
      "output=output+excluded.output, cache_write=cache_write+excluded.cache_write, "
      "cache_read=cache_read+excluded.cache_read",
      (_today(), guild_id or 0, int(tokens), float(cost_usd), *[int(p) for p in parts]), write=True)


def usage_breakdown_today():
    return q("SELECT COALESCE(SUM(calls),0) calls, COALESCE(SUM(input),0) input, COALESCE(SUM(output),0) output, "
             "COALESCE(SUM(cache_write),0) cache_write, COALESCE(SUM(cache_read),0) cache_read "
             "FROM usage WHERE day=?", (_today(),), one=True)


def spend_today(guild_id=None):
    if guild_id is None:
        return q("SELECT COALESCE(SUM(cost_usd),0) n FROM usage WHERE day=?", (_today(),), one=True)["n"]
    return q("SELECT COALESCE(SUM(cost_usd),0) n FROM usage WHERE day=? AND guild_id=?",
             (_today(), guild_id), one=True)["n"]


def spend_total():
    return q("SELECT COALESCE(SUM(cost_usd),0) n FROM usage", one=True)["n"] + q(
        "SELECT COALESCE(SUM(value),0) n FROM spend_carry", one=True)["n"]


def spend_by_guild_today():
    return {r["guild_id"]: r["cost_usd"] for r in q("SELECT guild_id, cost_usd FROM usage WHERE day=?", (_today(),))}


def usage_today(guild_id=None):
    if guild_id is None:
        r = q("SELECT COALESCE(SUM(tokens),0) n FROM usage WHERE day=?", (_today(),), one=True)
    else:
        r = q("SELECT COALESCE(SUM(tokens),0) n FROM usage WHERE day=? AND guild_id=?", (_today(), guild_id), one=True)
    return r["n"]


# ---------------- export + backup ----------------
def export_community_jsonl():
    rows = q("SELECT c.server, c.title AS question, c.body AS answer, c.license, c.disputed, c.contested, "
             "a.created_at FROM chunks c JOIN answers a ON a.id=c.answer_id "
             "WHERE c.source='community' ORDER BY c.id")
    return "\n".join(json.dumps(dict(r), ensure_ascii=False) for r in rows)


def backup(dest_dir, keep=14):
    os.makedirs(dest_dir, exist_ok=True)
    path = os.path.join(dest_dir, f"eqoa_hive-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.db")
    with closing(_con()) as src, closing(sqlite3.connect(path)) as dst:
        src.backup(dst)
    olds = sorted(f for f in os.listdir(dest_dir) if f.startswith("eqoa_hive-") and f.endswith(".db"))
    for f in olds[:-keep]:
        os.remove(os.path.join(dest_dir, f))
    return path
