"""./setup.sh --configure writes mail.env so that account.load() reads back exactly what was typed -- also a password
with quotes, a dollar sign, a backslash or spaces at its ends (found 2026-12-11: unquoted, a password starting and
ending with the same quote lost both)."""
import os
import shutil
import stat
import subprocess
from pathlib import Path

from mail_plugin import account

HERE = Path(__file__).resolve().parent.parent


def test_configure_keeps_the_password_exactly(tmp_path, monkeypatch):
    shutil.copy(HERE / "setup.sh", tmp_path / "setup.sh")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    (fake_bin / "uv").write_text("#!/bin/sh\nexit 0\n")              # no environment needed for this test
    (fake_bin / "uv").chmod(0o755)
    password = ' "it\'s $HOME \\ a test" '
    answers = "\n".join(["me@example.org", "Me Myself", "imap.example.org", "", "smtp.example.org", "587", "",
                         password]) + "\n"
    subprocess.run(["bash", str(tmp_path / "setup.sh"), "--configure"], input=answers, text=True, check=True,
                   capture_output=True, env={**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}"})
    env = tmp_path / "mail.env"
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    monkeypatch.setenv("MAIL_ENV_FILE", str(env))
    acc, why = account.load()
    assert acc is not None, why
    assert acc.imap_password == password and acc.smtp_password == password
    assert acc.name == "Me Myself" and acc.smtp_port == 587 and acc.imap_port == 993 and acc.imap_user == "me@example.org"
