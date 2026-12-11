"""What the mail tools accept (pure; tests tests/test_rules.py).

Threat model: the arguments come from a language model, and the model may have read a manipulated mail or web page
(prompt injection). So:
- addresses are single addresses (`name <a@b.c>` or `a@b.c`), never several in one string, never with line breaks --
  nothing can smuggle in an extra header (Bcc:) or recipient; at most MAX_RECIPIENTS per mail;
- subjects have no line breaks; bodies and lists are bounded;
- folders are plain names (no quotes, backslashes or line breaks reach the IMAP command), message ids are numbers
  (no ranges like `1:*` that would touch every mail);
- reading tools return someone else's text, marked as such; sending is marked `confirm: always` -- every mail waits
  for the person's yes in ai-serve, whatever the owner set (the gateway's tool hub enforces it).
Credentials never pass through here: the plugin reads them from its own file (mail_plugin/account.py)."""
from __future__ import annotations

import re
from email.utils import parseaddr
from typing import Any, List

MAX_RECIPIENTS = 10
MAX_SUBJECT = 300
MAX_BODY = 200_000
MAX_LIST = 100
MAX_UIDS = 200
_ADDR = re.compile(r"^[A-Za-z0-9._%+'-]{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")
_FOLDER = re.compile(r"^[^\"\\\r\n\x00-\x1f]{1,200}$")


class Refused(ValueError):
    pass


def _one_address(raw: Any) -> str:
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 320 or any(c in raw for c in "\r\n\x00,;"):
        raise Refused(f"not a single e-mail address: {raw!r:.80}")
    name, addr = parseaddr(raw)
    if not _ADDR.match(addr or "") or len(addr) > 254:
        raise Refused(f"not an e-mail address: {raw!r:.80}")
    return raw.strip()


def check_addresses(raw: Any) -> List[str]:
    items = [raw] if isinstance(raw, str) else raw
    if not isinstance(items, list) or not items:
        raise Refused("give at least one address")
    if len(items) > MAX_RECIPIENTS:
        raise Refused(f"at most {MAX_RECIPIENTS} recipients")
    return [_one_address(a) for a in items]


def check_subject(raw: Any) -> str:
    if not isinstance(raw, str) or len(raw) > MAX_SUBJECT or "\n" in raw or "\r" in raw:
        raise Refused(f"subject: one line, at most {MAX_SUBJECT} characters")
    return raw


def check_body(raw: Any) -> str:
    if not isinstance(raw, str) or len(raw) > MAX_BODY:
        raise Refused(f"body: text, at most {MAX_BODY} characters")
    return raw


def check_folder(raw: Any) -> str:
    if raw is None:
        return "INBOX"
    if not isinstance(raw, str) or not _FOLDER.match(raw):
        raise Refused(f"invalid folder name {raw!r:.60}")
    return raw


def check_uids(raw: Any) -> List[str]:
    if not isinstance(raw, list) or not raw or len(raw) > MAX_UIDS:
        raise Refused(f"uids: a list of 1 to {MAX_UIDS} message ids")
    out = []
    for u in raw:
        s = str(u) if isinstance(u, int) and not isinstance(u, bool) else u
        if not isinstance(s, str) or not s.isdigit() or len(s) > 12:
            raise Refused(f"invalid message id {u!r}")
        out.append(s)
    return out


def check_limit(raw: Any) -> int:
    if raw is None:
        return 20
    if isinstance(raw, bool) or not isinstance(raw, int) or not 1 <= raw <= MAX_LIST:
        raise Refused(f"limit: 1 to {MAX_LIST}")
    return raw


def check_search(raw: Any) -> str:
    if not isinstance(raw, str) or len(raw) > 200 or any(c in raw for c in '"\\\r\n\x00'):
        raise Refused("search: plain words, at most 200 characters")
    return raw
