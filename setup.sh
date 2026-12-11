#!/usr/bin/env bash
# Set up the plugin's environment (.venv: FastAPI). With --configure: asks for the mail account and writes mail.env
# (readable only by you). Needs uv or python3 with venv. Re-running is fine.
set -euo pipefail
cd "$(dirname "$0")"
if command -v uv >/dev/null; then
    [ -x .venv/bin/python ] || uv venv -q --python 3.12 .venv
    uv pip install -q --python .venv/bin/python -r requirements.txt
else
    [ -x .venv/bin/python ] || python3 -m venv .venv
    .venv/bin/pip install -q -r requirements.txt
fi
if [ "${1:-}" = "--configure" ]; then
    read -r -p "Your mail address: " addr
    read -r -p "Your name (shown as sender, optional): " name
    read -r -p "IMAP server (e.g. imap.example.org): " imap
    read -r -p "IMAP port [993]: " iport
    read -r -p "SMTP server (e.g. smtp.example.org): " smtp
    read -r -p "SMTP port [465; 587 = STARTTLS]: " sport
    read -r -p "Login name [$addr]: " user
    IFS= read -r -s -p "Password (an app password if your provider offers one): " pw; echo
    umask 077
    # each value in single quotes: account.py takes off one pair of quotes around a value and keeps the rest as typed
    {
        printf "MAIL_ADDRESS='%s'\nMAIL_NAME='%s'\n" "$addr" "$name"
        printf "IMAP_HOST='%s'\nIMAP_PORT='%s'\nIMAP_USER='%s'\nIMAP_PASSWORD='%s'\n" \
            "$imap" "${iport:-993}" "${user:-$addr}" "$pw"
        printf "SMTP_HOST='%s'\nSMTP_PORT='%s'\n" "$smtp" "${sport:-465}"
    } > mail.env
    chmod 600 mail.env
    echo "saved in mail.env (readable only by you). Folder names: DRAFTS_FOLDER / SENT_FOLDER there if yours differ."
else
    echo "ready -- now ./setup.sh --configure to enter the mail account"
fi
