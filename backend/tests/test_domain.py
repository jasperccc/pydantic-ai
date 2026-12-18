import pytest

from app.domain.errors import UnsupportedFileType
from app.domain.files import ensure_allowed, guess_mime
from app.domain.naming import next_unique_name, sanitize_filename
from app.domain.title import derive_title


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("report.md", "report.md"),
        ("../../etc/passwd", "passwd"),
        ("a<b>:c?.txt", "a_b_c_.txt"),
        ("  .hidden ", "hidden"),
        ("", "file"),
        ("x" * 200 + ".csv", "x" * 76 + ".csv"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


def test_next_unique_name():
    assert next_unique_name("a.csv", lambda name: False) == "a.csv"
    taken = {"a.csv", "a-2.csv"}
    assert next_unique_name("a.csv", lambda name: name in taken) == "a-3.csv"


def test_guess_mime():
    assert guess_mime("a.md").startswith("text/markdown")
    assert guess_mime("a.csv").startswith("text/plain")
    assert guess_mime("a.bin") == "application/octet-stream"


def test_ensure_allowed():
    ensure_allowed("report.md")
    with pytest.raises(UnsupportedFileType):
        ensure_allowed("run.exe")


def test_derive_title():
    assert derive_title("  帮我  分析这份数据\n并画图  ") == "帮我 分析这份数据 并画图"
    assert derive_title("一" * 30) == "一" * 20
    assert derive_title("   ") is None
