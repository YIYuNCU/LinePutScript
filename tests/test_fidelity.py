"""C# behavioral fidelity tests (escaping fuzz, .NET numbers/dates, SetObject)."""

from datetime import datetime, timezone

from lineputscript import (
    LPS,
    FInt64,
    Line,
    LineDict,
    LpsDict,
    SetObject,
    Sub,
    text_dereplace,
    text_replace,
)
from lineputscript.utils.numeric import (
    format_double,
    try_parse_date_strict,
    try_parse_double,
    try_parse_int32,
    try_parse_int64,
)


def _reference_replace(s: str) -> str:
    return (
        s.replace("|", "/|")
        .replace("/", "/!")
        .replace(":|", "/stop")
        .replace("\t", "/tab")
        .replace("\n", "/n")
        .replace("\r", "/r")
        .replace("#", "/id")
        .replace(",", "/com")
    )


def _reference_dereplace(s: str) -> str:
    return (
        s.replace("/stop", ":|")
        .replace("/equ", "=")
        .replace("/tab", "\t")
        .replace("/n", "\n")
        .replace("/r", "\r")
        .replace("/id", "#")
        .replace("/com", ",")
        .replace("/!", "/")
        .replace("/|", "|")
    )


def test_escaping_fuzz_equivalence_20000() -> None:
    alphabet = list("/!|:stopequabnridcm#,\t\n\r=x")
    tokens = ["/stop", "/equ", "/tab", "/n", "/r", "/id", "/com", "/!", "/|", "/!|", ":|"]
    seed = 7

    def rnd() -> float:
        nonlocal seed
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        return seed / 0x7FFFFFFF

    for _ in range(20000):
        length = int(rnd() * 14)
        parts = []
        for _ in range(length):
            if rnd() < 0.3:
                parts.append(tokens[int(rnd() * len(tokens))])
            else:
                parts.append(alphabet[int(rnd() * len(alphabet))])
        s = "".join(parts)
        assert text_replace(s) == _reference_replace(s), f"replace mismatch on {s!r}"
        assert text_dereplace(s) == _reference_dereplace(s), f"dereplace mismatch on {s!r}"


def test_dotnet_format_double_and_try_parse() -> None:
    assert format_double(0.1) == "0.1"
    assert format_double(1.0) == "1"
    assert format_double(1e15) == "1E+15"
    assert format_double(123456789012345.0) == "123456789012345"
    assert format_double(0.0001) == "0.0001"
    assert format_double(0.00001) == "1E-05"
    assert format_double(1.5e-7) == "1.5E-07"
    assert format_double(-2.5e20) == "-2.5E+20"
    assert format_double(0.7000000000000001) == "0.7000000000000001"
    assert format_double(float("nan")) == "NaN"
    assert format_double(float("-inf")) == "-Infinity"
    assert format_double(float("inf")) == "Infinity"
    assert format_double(-0.0) == "-0"
    assert format_double(0.0) == "0"

    assert try_parse_int32("12") == 12
    assert try_parse_int32(" -7 ") == -7
    assert try_parse_int32("2147483648") is None
    assert try_parse_int32("1.5") is None
    assert try_parse_int32("abc") is None
    assert try_parse_int64("9223372036854775807") == 9223372036854775807
    assert try_parse_int64("9223372036854775808") is None
    assert try_parse_double("1,234.5") == 1234.5
    assert try_parse_double("1e3") == 1000.0
    assert try_parse_double("0x10") is None
    assert try_parse_double("") is None

    dt = try_parse_date_strict("2024-03-05 06:07:08")
    assert dt == datetime(2024, 3, 5, 6, 7, 8, tzinfo=timezone.utc)
    assert try_parse_date_strict("2024-02-31") is None


def test_set_object_conversion_fidelity() -> None:
    o = SetObject.from_boolean(True)
    assert o.get_store_string() == "True"
    assert o.get_integer() == 1
    assert o.get_date_time().year == 9999
    assert o.get_float() == FInt64.One

    o2 = SetObject.from_boolean(False)
    assert o2.get_store_string() == "False"
    assert o2.get_date_time().year == 1
    assert o2.get_float() == FInt64.Zero

    # Equality matches by store string
    assert SetObject.from_int(42) == SetObject("42")
    assert SetObject.from_int(42) == 42
    assert SetObject.from_int(42) == "42"

    # LPS length uses display text
    doc = LPS("a#1:|x/ny")
    assert doc.length == 14  # 3 + name(1) + info(1) + display("x\ny"=3) + 6

    # LineDict / LpsDict behavior
    ld = LineDict()
    ld.find_or_add("k").info_display = "a|b"
    assert ld.find("k", "a|b") is not None
    assert ld.find("k", "a/!|b") is None

    d = LpsDict()
    d.set_line_bool("flag", True)
    d["n"].info_to_int = 9
    assert d.get_line_bool("flag") is True
    assert d.get_line_int("n") == 9
    assert d.get_line_date_time("none").year == 1
