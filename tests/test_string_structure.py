"""Tests for StringStructure (/n-delimited key=value dictionary)."""

from datetime import datetime, timezone

from lineputscript import FInt64, StringStructure, Sub, gbol, gdat, gdbe, gflt, gi64, gint, gstr


def test_string_structure_crud_and_types() -> None:
    backing = [""]
    ss = StringStructure(lambda v: backing.__setitem__(0, v), lambda: backing[0])

    ss.set_string("greeting", "hello\nworld|a#b,c")
    assert ss.get_string("greeting") == "hello\nworld|a#b,c"
    assert ss["greeting"] == "hello\nworld|a#b,c"
    assert ss.get_string("missing", "def") == "def"
    assert ss["missing"] == ""

    ss.set_bool("flag", True)
    assert ss.get_bool("flag") is True
    assert ss.get_bool("no_flag", True) is True

    ss.set_int("num", 42)
    assert ss.get_int("num") == 42

    ss.set_int64("big", 9_000_000_000_000)
    assert ss.get_int64("big") == 9_000_000_000_000

    ss.set_double("pi", 3.14)
    assert ss.get_double("pi") == 3.14

    ss.set_float("money", FInt64.from_double(12.34))
    assert ss.get_float("money").to_double() == 12.34

    dt = datetime(2025, 6, 15, 10, 20, 30, tzinfo=timezone.utc)
    ss.set_date_time("when", dt)
    assert ss.get_date_time("when") == dt
    assert ss.get_date_time("no_when").year == 1

    assert "flag" in ss
    assert ss.contains_key("flag")
    assert len(ss) == ss.count == 7
    assert ss.remove("flag") is True
    assert ss.remove("flag") is False
    assert "flag" not in ss

    ss.set_string("num", None)
    assert "num" not in ss

    ss.clear()
    assert len(ss) == 0
    assert backing[0] == ""


def test_string_structure_gobj_and_sub_cache_invalidation() -> None:
    sub = Sub("meta", "")
    sub.infos[gint("k")] = 99
    sub.infos[gstr("s")] = "abc"
    sub.infos[gbol("b")] = True
    sub.infos[gi64("l")] = 1234567890123
    sub.infos[gdbe("d")] = 0.25
    sub.infos[gflt("f")] = FInt64.from_double(7.5)
    dt = datetime(2024, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    sub.infos[gdat("t")] = dt

    assert sub.infos[gint("k")] == 99
    assert sub.infos[gstr("s")] == "abc"
    assert sub.infos[gbol("b")] is True
    assert sub.infos[gi64("l")] == 1234567890123
    assert sub.infos[gdbe("d")] == 0.25
    assert sub.infos[gflt("f")].to_double() == 7.5
    assert sub.infos[gdat("t")] == dt

    # Replacing sub.info externally invalidates infos cache
    sub.info = "x=1/ny=2/n"
    assert sub.infos.get_int("x") == 1
    assert sub.infos.get_int("y") == 2
    assert sub.infos.get_string("s") is None
