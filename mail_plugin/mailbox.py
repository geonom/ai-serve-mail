"""Talking to the mail server (stdlib imaplib/smtplib, TLS only; a fresh connection per call). Blocking -- the app
runs these in a thread. Arguments are checked by mail_plugin/rules.py before they get here. Tests: tests/test_mailbox.py
(a fake IMAP and SMTP server object)."""
from __future__ import annotations

import imaplib
import re
import smtplib
import ssl
import time
from contextlib import contextmanager
from email import message_from_bytes, policy
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, formatdate
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional

from mail_plugin.account import Account

MAX_TEXT = 50_000
IMAP_SSL = imaplib.IMAP4_SSL          # tests put a fake here
SMTP_SSL = smtplib.SMTP_SSL
SMTP = smtplib.SMTP


class MailError(Exception):
    pass


def _q(folder: str) -> str:
    return '"' + folder + '"'           # rules.check_folder allows no quotes or backslashes inside


@contextmanager
def imap(acc: Account):
    try:
        c = IMAP_SSL(acc.imap_host, acc.imap_port, ssl_context=ssl.create_default_context(), timeout=30)
    except TypeError:                   # Python < 3.9 has no timeout argument
        c = IMAP_SSL(acc.imap_host, acc.imap_port, ssl_context=ssl.create_default_context())
    except (OSError, imaplib.IMAP4.error) as e:
        raise MailError(f"can't reach the mail server ({type(e).__name__})")
    try:
        try:
            c.login(acc.imap_user, acc.imap_password)
        except imaplib.IMAP4.error:
            raise MailError("the mail server refused the login -- check the account in mail.env")
        try:
            yield c
        except (imaplib.IMAP4.error, OSError) as e:   # IMAP4.abort is one: a dropped connection, a garbled answer
            raise MailError(f"the mail server broke off ({type(e).__name__}) -- try again")
    finally:
        try:
            c.logout()
        except Exception:
            pass


def _ok(typ, data, what: str):
    if typ != "OK":
        detail = data[0].decode(errors="replace") if data and isinstance(data[0], bytes) else ""
        raise MailError(f"{what} failed {detail}".strip())
    return data


def _hdr(value: Optional[str]) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
        elif tag in ("br", "p", "div", "li", "tr", "h1", "h2", "h3"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def _html_text(html: str) -> str:
    p = _Text()
    p.feed(html)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", "".join(p.parts))).strip()


def folders(acc: Account) -> List[str]:
    with imap(acc) as c:
        data = _ok(*c.list(), "listing folders")
    out = []
    for line in data:
        if not isinstance(line, bytes):
            continue
        m = re.search(rb'"([^"]*)"\s*$', line) or re.search(rb"\s(\S+)\s*$", line)
        if m:
            out.append(m.group(1).decode("utf-8", errors="replace"))
    return out


def list_messages(acc: Account, folder: str, limit: int, unread_only: bool = False,
                  search: Optional[str] = None) -> List[Dict[str, Any]]:
    with imap(acc) as c:
        _ok(*c.select(_q(folder), readonly=True), f"opening {folder}")
        criteria = ["UNSEEN"] if unread_only else ["ALL"]
        if search:
            criteria = (["UNSEEN"] if unread_only else []) + ["TEXT"]
            if search.isascii():
                criteria.append('"' + search + '"')
            else:                       # imaplib sends arguments as ASCII; other words go as a literal after them
                c.literal = search.encode("utf-8")
            typ, data = c.uid("SEARCH", "CHARSET", "UTF-8", *criteria)
        else:
            typ, data = c.uid("SEARCH", *criteria)
        uids = _ok(typ, data, "searching")[0].split()[-limit:]
        out = []
        for uid in reversed(uids):
            typ, data = c.uid("FETCH", uid, "(FLAGS RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])")
            _ok(typ, data, "reading headers")
            raw = next((d[1] for d in data if isinstance(d, tuple)), b"")
            meta = next((d[0] for d in data if isinstance(d, tuple)), b"")
            msg = message_from_bytes(raw)
            out.append({"uid": uid.decode(), "from": _hdr(msg.get("From")), "to": _hdr(msg.get("To")),
                        "subject": _hdr(msg.get("Subject")), "date": msg.get("Date", ""),
                        "seen": b"\\Seen" in meta})
        return out


def read_message(acc: Account, folder: str, uid: str) -> Dict[str, Any]:
    with imap(acc) as c:
        _ok(*c.select(_q(folder), readonly=True), f"opening {folder}")
        typ, data = c.uid("FETCH", uid, "(FLAGS BODY.PEEK[])")
        _ok(typ, data, "reading the message")
        raw = next((d[1] for d in data if isinstance(d, tuple)), None)
        if raw is None:
            raise MailError(f"no message {uid} in {folder}")
    msg = message_from_bytes(raw, policy=policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))
    text = ""
    if body is not None:
        content = body.get_content()
        text = _html_text(content) if body.get_content_type() == "text/html" else content
    attachments = [{"name": part.get_filename() or "(unnamed)", "type": part.get_content_type(),
                    "bytes": len(part.get_payload(decode=True) or b"")} for part in msg.iter_attachments()]
    cut = len(text) > MAX_TEXT
    return {"uid": uid, "folder": folder, "from": str(msg.get("From", "")), "to": str(msg.get("To", "")),
            "cc": str(msg.get("Cc", "")), "subject": str(msg.get("Subject", "")), "date": str(msg.get("Date", "")),
            "message_id": str(msg.get("Message-ID", "")), "text": text[:MAX_TEXT], "text_cut": cut,
            "attachments": attachments}


def move(acc: Account, folder: str, uids: List[str], to_folder: str) -> int:
    with imap(acc) as c:
        _ok(*c.select(_q(folder)), f"opening {folder}")
        seq = ",".join(uids)
        caps = getattr(c, "capabilities", ()) or ()
        if "MOVE" in caps:
            _ok(*c.uid("MOVE", seq, _q(to_folder)), f"moving to {to_folder}")
        else:
            _ok(*c.uid("COPY", seq, _q(to_folder)), f"copying to {to_folder}")
            _ok(*c.uid("STORE", seq, "+FLAGS", "(\\Deleted)"), "marking the originals")
            if "UIDPLUS" in caps:
                _ok(*c.uid("EXPUNGE", seq), "removing the originals")
            else:
                _ok(*c.expunge(), "removing the originals")
        return len(uids)


def mark(acc: Account, folder: str, uids: List[str], seen: bool) -> int:
    with imap(acc) as c:
        _ok(*c.select(_q(folder)), f"opening {folder}")
        _ok(*c.uid("STORE", ",".join(uids), "+FLAGS" if seen else "-FLAGS", "(\\Seen)"), "marking")
        return len(uids)


def compose(acc: Account, to: List[str], subject: str, body: str, cc: Optional[List[str]] = None,
            in_reply_to: Optional[str] = None) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = formataddr((acc.name, acc.address)) if acc.name else acc.address
    msg["To"] = ", ".join(to)
    if cc:
        msg["Cc"] = ", ".join(cc)
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=acc.address.split("@")[-1])
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to
    msg.set_content(body)
    return msg


def save_draft(acc: Account, msg: EmailMessage) -> str:
    with imap(acc) as c:
        _ok(*c.append(_q(acc.drafts), "(\\Draft)", imaplib.Time2Internaldate(time.time()), msg.as_bytes()),
            f"saving the draft in {acc.drafts}")
    return acc.drafts


def send(acc: Account, msg: EmailMessage) -> None:
    ctx = ssl.create_default_context()
    try:
        if acc.smtp_port == 465:
            s = SMTP_SSL(acc.smtp_host, acc.smtp_port, context=ctx, timeout=30)
        else:
            s = SMTP(acc.smtp_host, acc.smtp_port, timeout=30)
            s.starttls(context=ctx)          # never in the clear
        with s:
            s.login(acc.smtp_user, acc.smtp_password)
            s.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise MailError("the mail server refused the login for sending -- check the account in mail.env")
    except (smtplib.SMTPException, OSError) as e:
        raise MailError(f"sending failed ({type(e).__name__})")
    try:                                     # a copy in Sent, like a mail program would
        with imap(acc) as c:
            c.append(_q(acc.sent), "(\\Seen)", imaplib.Time2Internaldate(time.time()), msg.as_bytes())
    except MailError:
        pass
