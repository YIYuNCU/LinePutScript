"""Tests for Line, LineDict (Line_D), gobj typed indexers, and C# APIs."""

from datetime import datetime, timezone

import pytest

from lineputscript import (
    FInt64,
    Line,
    Line_D,
    LineDict,
    Sub,
    gbol,
    gdat,
    gdbe,
    gflt,
    gi64,
    gint,
    gstr,
)


def test_line_parse_serialize_and_crud() -> None:
    raw = "cfg#main:|host#localhost:|port#8080:|body/ntext///a comment"
    line = Line(raw)
    assert line.name == "cfg"
    assert line.info == "main"
    assert line.count == 2
    assert line.text == "body/ntext"
    assert line.text_display == "body\ntext"
    assert line.comments == "a comment"
    assert line.to_string() == raw
    assert str(line) == raw

    # Empty head omits :| in to_string(), emits :| in to_lps_string()
    empty = Line()
    assert empty.to_string() == ""
    assert empty.to_lps_string() == ":|"
    sb: list[str] = []
    empty.to_string(sb)
    assert sb == ["\n", ":|"]

    # Add, replace, insert, remove
    first = Sub("k", "1")
    line.add_sub(first)
    line.add_or_replace_sub(Sub("k", "2"))
    assert first.info == "2"
    assert line.contains("k")
    assert line.contains(first)
    assert "k" in line
    assert line.index_of("k") == 2

    line.add_sub(Sub("k", "3"))
    assert line.indexs_of("k") == [2, 3]
    assert len(line.find_all("k")) == 2
    line.remove_all("k")
    assert not line.contains("k")

    line.insert_sub(0, Sub("first", "0"))
    assert line[0].name == "first"
    assert line[-1].name == "port"
    with pytest.raises(IndexError):
        _ = line[99]


def test_line_gobj_typed_indexers_and_csharp_overloads() -> None:
    line = Line("player", "hero")
    dt = datetime(2025, 3, 4, 5, 6, 7, tzinfo=timezone.utc)

    line[gstr("title")] = "Knight|1"
    line[gbol("active")] = True
    line[gint("hp")] = 100
    line[gi64("exp")] = 9_999_999_999
    line[gdbe("crit")] = 0.25
    line[gdat("joined")] = dt
    line[gflt("gold")] = FInt64.from_double(123.45)

    assert line[gstr("title")] == "Knight|1"
    assert line[gbol("active")] is True
    assert line[gint("hp")] == 100
    assert line[gi64("exp")] == 9_999_999_999
    assert line[gdbe("crit")] == 0.25
    assert line[gdat("joined")] == dt
    assert line[gflt("gold")].to_double() == 123.45

    # Missing keys return C# defaults
    assert line[gstr("missing")] is None
    assert line[gbol("missing")] is False
    assert line[gint("missing")] == 0
    assert line[gdat("missing")].year == 1
    assert line[gflt("missing")] == FInt64.Zero

    # C# overloaded GetString / SetString (0 args = own info, 1+ args = child sub)
    assert line.GetString() == "hero"
    assert line.GetString("title") == "Knight|1"
    assert line.GetString("none", "fallback") == "fallback"
    line.SetString("champion")
    assert line.Info == "champion"
    line.SetString("title", "Paladin")
    assert line.GetString("title") == "Paladin"
    assert line.GetInt("hp") == 100
    assert line.GetBool("active") is True
    line.SetInt("hp", 200)
    assert line[gint("hp")] == 200


def test_line_dict_unique_keys_and_display_matching() -> None:
    assert Line_D is LineDict
    d = LineDict("root", "")
    d.add_sub(Sub("a", "1"))
    d.add_sub(Sub("a", "2"))
    assert d.count == 1
    assert d.find("a") is not None
    assert d.find("a").info == "2"

    d["b"].info_display = "p|q"
    assert d.find("b", "p|q") is not None
    assert d.find_info("p|q") is not None
    assert d.contains(Sub("a", "anything")) is True

    raw = "name#info:|a#1:|b#2:|text"
    assert LineDict(raw).to_string() == raw
