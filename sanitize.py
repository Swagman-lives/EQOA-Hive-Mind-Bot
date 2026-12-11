# SPDX-License-Identifier: AGPL-3.0-or-later
"""Text cleanup for community-written text."""
import re
import unicodedata

# zero-width characters, soft hyphen, and bidi controls (used to hide or visually reverse text)
INVISIBLE = re.compile("[­؜᠎​-‏‪-‮⁠-⁤⁦-⁯﻿]")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
MENTION = re.compile(r"<@[!&]?\d+>|<#\d+>|<id:\w+>")
CUSTOM_EMOJI = re.compile(r"<a?:(\w{1,32}):\d+>")
EVERYONE = re.compile(r"@\s*(everyone|here)\b", re.I)
INVITE = re.compile(r"(?:https?://)?(?:www\.)?(?:discord(?:app)?\.com/invite|discord\.gg|dsc\.gg)/[\w-]+", re.I)
MASKED_LINK = re.compile(r"\[([^\]\n]{0,200})\]\(\s*<?(\S+?)>?(?:\s+\"[^\"]*\")?\s*\)")
HEADING = re.compile(r"(?m)^[ \t]*(?:#{1,6}|-#)[ \t]+")
SPACES = re.compile(r"[ \t]{3,}")
BLANKS = re.compile(r"\n{3,}")
NAME_MARKUP = re.compile(r"[*_~`|>\[\]()#]")


def _limit_combining(text, keep=2):
    out, run = [], 0
    for ch in text:
        if unicodedata.combining(ch):
            run += 1
            if run > keep:
                continue
        else:
            run = 0
        out.append(ch)
    return "".join(out)


def clean_text(text, max_len=1000):
    t = unicodedata.normalize("NFKC", text or "")      # look-alike fullwidth/compat characters -> normal ones
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    t = INVISIBLE.sub("", t)
    t = CONTROL.sub("", t)
    t = _limit_combining(t)
    t = MENTION.sub("", t)
    t = CUSTOM_EMOJI.sub(r":\1:", t)
    t = EVERYONE.sub(r"\1", t)
    t = INVITE.sub("[invite link removed]", t)
    t = MASKED_LINK.sub(lambda m: f"{m.group(1)} ({m.group(2)})" if m.group(1).strip() else m.group(2), t)
    t = HEADING.sub("", t)
    t = SPACES.sub("  ", t)
    t = "\n".join(line.rstrip() for line in t.split("\n"))
    t = BLANKS.sub("\n\n", t)
    return t.strip()[:max_len]


def clean_name(name, max_len=32):
    t = clean_text(name, 200).replace("\n", " ")
    t = NAME_MARKUP.sub("", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:max_len] or "someone"


def for_prompt(text):
    """Escape text placed inside prompt tags."""
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
