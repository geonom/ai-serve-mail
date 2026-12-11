"""Every mail tool reads or acts on the owner's own mail: ai-serve shows them under "Your data" and doesn't offer them
to agents through MCP unless the owner allows it."""
from mail_plugin import app as A


def test_every_mail_tool_is_personal():
    assert A.TOOLS and all(t["personal"] is True and "mail" in t["reads"] for t in A.TOOLS)
