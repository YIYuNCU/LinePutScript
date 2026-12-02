"""Tests for text_replace / text_dereplace escaping."""

from lineputscript import Sub, TextDeReplace, TextReplace, text_dereplace, text_replace


def test_text_replace_special_characters() -> None:
    assert text_replace(None) == ""
    assert text_replace("") == ""
    assert text_replace("plain text 123") == "plain text 123"
    assert text_replace("a|b") == "a/!|b"
    assert text_replace("a/b") == "a/!b"
    assert text_replace("a:|b") == "a:/!|b"
    assert text_replace("a\tb\nc\rd#e,f") == "a/tabb/nc/rd/ide/comf"


def test_text_dereplace_sequences() -> None:
    assert text_dereplace(None) == ""
    assert text_dereplace("") == ""
    assert text_dereplace("plain") == "plain"
    assert text_dereplace("a/stopb") == "a:|b"
    assert text_dereplace("a/equb") == "a=b"
    assert text_dereplace("a/tabb/nc/rd/ide/comf") == "a\tb\nc\rd#e,f"
    assert text_dereplace("a/!|b") == "a|b"
    assert text_dereplace("a/|b") == "a|b"
    assert text_dereplace("a/!b") == "a/b"
    assert text_dereplace("a/!!|b") == "a/!|b"


def test_round_trip_and_csharp_aliases() -> None:
    samples = [
        "hello|world",
        "/!|",
        "::||",
        "x:|y",
        "/stop",
        "a/n",
        "1,2#3",
        "\r\n\t",
        "https://api.openai.com/v1",
        "中文/测试|数据#值,列表",
    ]
    for s in samples:
        escaped = TextReplace(s)
        assert escaped == Sub.TextReplace(s)
        assert TextDeReplace(escaped) == s
        assert Sub.TextDeReplace(escaped) == s
