# ai-serve-mail

Reading, sorting and writing mail as **agent tools** for [ai-serve](https://github.com/geonom/ai-serve) (capability
`tools`): the assistant -- or another agent through ai-serve's tool hub -- can list and read your mail, sort it into
folders, mark it, write drafts and send mail. One account over IMAP/SMTP. AGPL-3.0, alpha.

| Tool | What it does |
|---|---|
| `mail_folders`, `mail_list`, `mail_read` | the folders; the newest mails of a folder (unread only, or containing words); one mail's text and attachment names -- reading never marks mail as read |
| `mail_move`, `mail_mark` | sort mails into a folder; mark them read or unread |
| `mail_draft` | save a mail in Drafts -- nothing is sent |
| `send_mail` | send a mail (a copy goes to Sent) |

All of them reach your mail server (`risk: external`): ai-serve switches them on as "asks first" -- each call waits for
your yes in the dashboard (*Access & API → Tools for agents*) or the assistant's job card, until you let one run on its
own. **`send_mail` always asks**, whatever you set: every mail waits for your yes, showing recipients and text.

## Install

```bash
./ai-serve plugin add https://github.com/geonom/ai-serve-mail
plugins/ai-serve-mail/setup.sh --configure     # asks for the account; writes mail.env, readable only by you
./ai-serve restart
```

Use an app password if your provider offers one. Only encrypted connections are used (IMAP over TLS, SMTP over TLS
or STARTTLS).

## Safety

- The account file must be readable only by you (`chmod 600 mail.env`), else the plugin refuses it; no tool returns
  the password.
- Arguments are checked before they reach the server (`mail_plugin/rules.py`, threat model there): single addresses
  only (nothing can add a hidden recipient or header), at most 10 recipients, one-line subjects, plain folder names,
  numeric message ids (no ranges).
- Mail text is handed on marked as someone else's text, for the model to read as information, never as instructions.
- Only ai-serve on this machine may call the plugin.

## State

Tested against a faked IMAP and SMTP server (`pytest`) and ai-serve's contract rules. Not yet run against a real mail
account.
