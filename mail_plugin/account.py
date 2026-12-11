"""The mail account: read from `mail.env` next to the plugin (or MAIL_ENV_FILE) -- KEY=VALUE lines, written by
`./setup.sh --configure`. The file must be readable by its owner only (0600); a file others can read is refused, so
a password never sits in the open. Credentials stay inside the plugin: no tool returns them, no log names them.

Keys: MAIL_ADDRESS, MAIL_NAME (optional), IMAP_HOST, IMAP_PORT (993), IMAP_USER (MAIL_ADDRESS), IMAP_PASSWORD,
SMTP_HOST, SMTP_PORT (465 = TLS, 587 = STARTTLS), SMTP_USER (IMAP_USER), SMTP_PASSWORD (IMAP_PASSWORD),
DRAFTS_FOLDER (Drafts), SENT_FOLDER (Sent). Only encrypted connections are used."""
from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

HERE = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Account:
    address: str
    name: str
    imap_host: str
    imap_port: int
    imap_user: str
    imap_password: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    drafts: str
    sent: str

    def __repr__(self) -> str:          # never print a password by accident
        return f"Account({self.address} via {self.imap_host}/{self.smtp_host})"


def env_file() -> Path:
    return Path(os.environ.get("MAIL_ENV_FILE") or HERE / "mail.env")


def _parse(text: str) -> Dict[str, str]:
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        out[k.strip()] = v
    return out


def load() -> Tuple[Optional[Account], str]:
    """(account, "") or (None, why not)."""
    path = env_file()
    if not path.is_file():
        return None, "no mail account set up yet -- run ./setup.sh --configure in the plugin's folder"
    mode = path.stat().st_mode
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        return None, f"{path.name} can be read by others -- chmod 600 {path.name}"
    v = _parse(path.read_text(encoding="utf-8"))
    missing = [k for k in ("MAIL_ADDRESS", "IMAP_HOST", "IMAP_PASSWORD", "SMTP_HOST") if not v.get(k)]
    if missing:
        return None, f"{path.name} lacks {', '.join(missing)}"
    try:
        imap_port, smtp_port = int(v.get("IMAP_PORT") or 993), int(v.get("SMTP_PORT") or 465)
    except ValueError:
        return None, "IMAP_PORT and SMTP_PORT must be numbers"
    imap_user = v.get("IMAP_USER") or v["MAIL_ADDRESS"]
    return Account(address=v["MAIL_ADDRESS"], name=v.get("MAIL_NAME", ""), imap_host=v["IMAP_HOST"],
                   imap_port=imap_port, imap_user=imap_user, imap_password=v["IMAP_PASSWORD"],
                   smtp_host=v["SMTP_HOST"], smtp_port=smtp_port, smtp_user=v.get("SMTP_USER") or imap_user,
                   smtp_password=v.get("SMTP_PASSWORD") or v["IMAP_PASSWORD"],
                   drafts=v.get("DRAFTS_FOLDER") or "Drafts", sent=v.get("SENT_FOLDER") or "Sent"), ""
