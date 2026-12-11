"""What the mail tools accept (mail_plugin/rules.py, pure) -- written before the rules. Arguments come from a language
model that may have read a manipulated mail or page: addresses must be addresses (no extra headers smuggled in),
recipients and sizes are bounded, folders and message ids are plain."""
import pytest

from mail_plugin import rules as R


def test_addresses():
    assert R.check_addresses(["anna@example.org", "Ben Box <ben@example.org>"]) == [
        "anna@example.org", "Ben Box <ben@example.org>"]
    assert R.check_addresses("anna@example.org") == ["anna@example.org"]


@pytest.mark.parametrize("bad", [
    [], [""], ["not an address"], ["anna@example.org\nBcc: evil@example.org"], ["anna@example.org\r"],
    ["a@b"], ["<@example.org>"], [3], ["x" * 300 + "@example.org"], "a@example.org, b@example.org",
])
def test_bad_addresses(bad):
    with pytest.raises(R.Refused):
        R.check_addresses(bad)


def test_not_too_many_recipients():
    with pytest.raises(R.Refused):
        R.check_addresses([f"p{i}@example.org" for i in range(R.MAX_RECIPIENTS + 1)])


def test_subject_and_body():
    assert R.check_subject("Hello") == "Hello"
    for bad in ("Hi\nBcc: x@example.org", "x" * (R.MAX_SUBJECT + 1), 3):
        with pytest.raises(R.Refused):
            R.check_subject(bad)
    assert R.check_body("line 1\nline 2") == "line 1\nline 2"
    with pytest.raises(R.Refused):
        R.check_body("x" * (R.MAX_BODY + 1))


def test_folders_and_ids():
    assert R.check_folder("INBOX") == "INBOX"
    assert R.check_folder("Archiv/2026") == "Archiv/2026"
    assert R.check_folder(None) == "INBOX"
    for bad in ('IN"BOX', "a\nb", "", "x" * 300, "a\\b", 5):
        with pytest.raises(R.Refused):
            R.check_folder(bad)
    assert R.check_uids(["12", 13]) == ["12", "13"]
    for bad in ([], ["1:*"], ["-1"], ["abc"], "12", [str(i) for i in range(R.MAX_UIDS + 1)]):
        with pytest.raises(R.Refused):
            R.check_uids(bad)


def test_limits_and_search():
    assert R.check_limit(None) == 20 and R.check_limit(5) == 5
    for bad in (0, R.MAX_LIST + 1, "5", True):
        with pytest.raises(R.Refused):
            R.check_limit(bad)
    assert R.check_search("Rechnung") == "Rechnung"
    for bad in ('a"b', "a\nb", "x" * 201):
        with pytest.raises(R.Refused):
            R.check_search(bad)
