"""Tests for LPS, LpsDict (LPS_D), LpsDocument cursor, and file I/O."""

from datetime import datetime, timezone
from pathlib import Path

from lineputscript import (
    LPS,
    LPS_D,
    FInt64,
    Line,
    LpsDict,
    LpsDocument,
    Sub,
    gbol,
    gdat,
    gdbe,
    gflt,
    gi64,
    gint,
    gstr,
)


def test_lps_parse_continuations_bom_and_queries() -> None:
    src = "\ufeffa#1:|s1#v1:|hello:\n|world\r\n\r\n   \nb#2:|s2#v2:|soft:\n:wrap"
    doc = LPS(src)
    assert doc.count == 3
    assert doc[0].name == "a"
    assert doc[0].text == "hello/nworld"
    assert doc[0].text_display == "hello\nworld"
    assert doc[1].name == "   "
    assert doc[2].text == "softwrap"

    assert doc.contains_line("a")
    assert doc.contains_sub("s2")
    assert doc.find_sub("s2").info == "v2"
    assert doc.find_sub_info("v1").name == "s1"
    assert len(doc.search_all_sub("s")) == 2


def test_lps_gobj_and_csharp_aliases() -> None:
    doc = LPS()
    dt = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    doc[gstr("title")] = "VPet"
    doc[gbol("debug")] = True
    doc[gint("ver")] = 2
    doc[gi64("uid")] = 12345678901234567
    doc[gdbe("vol")] = 0.8
    doc[gdat("created")] = dt
    doc[gflt("balance")] = FInt64.from_double(99.5)

    assert doc[gstr("title")] == "VPet"
    assert doc.GetString("title") == "VPet"
    assert doc[gbol("debug")] is True
    assert doc.GetBool("debug") is True
    assert doc[gint("ver")] == 2
    assert doc.GetInt("ver") == 2
    assert doc[gi64("uid")] == 12345678901234567
    assert doc.GetInt64("uid") == 12345678901234567
    assert doc[gdbe("vol")] == 0.8
    assert doc.GetDouble("vol") == 0.8
    assert doc[gdat("created")] == dt
    assert doc.GetDateTime("created") == dt
    assert doc[gflt("balance")].to_double() == 99.5
    assert doc.GetFloat("balance").to_double() == 99.5


def test_lps_document_cursor_operations() -> None:
    doc = LpsDocument("first#1:|\nsecond#2:|\nthird#3:|")
    assert doc.line_node == 0
    assert doc.read_can_next() is True
    assert doc.read().name == "first"

    n1 = doc.read_next()
    assert n1.name == "first"
    assert doc.line_node == 1

    doc.append("inserted", "x")
    assert doc.count == 4
    assert doc[2].name == "inserted"

    doc.append_sub(Sub("extra", "ok"))
    assert doc[1].find("extra").info == "ok"

    doc.append_sub_by_name("tag", "a|b")
    assert doc[1].find("tag").info_display == "a|b"

    doc.read_end()
    assert doc.read_can_next() is False
    assert doc.read() is None
    assert doc.read_next() is None

    doc.read_reset()
    assert doc.LineNode == 0
    doc.LineNode = -5
    assert doc.LineNode == 0
    doc.LineNode = 999
    assert doc.LineNode == doc.Count


def test_lps_dict_and_file_round_trip(tmp_path: Path) -> None:
    assert LPS_D is LpsDict
    src = "hello#你好:|\nbye#再见:|\nhello#hi:|"
    d = LpsDict(src)
    assert d.count == 2
    assert d.get_line_string("hello") == "hi"
    assert d.get_line_string("missing", "dflt") == "dflt"
    assert d.find_line("bye", "再见") is not None
    assert d.to_string() == "hello#hi:|\nbye#再见:|"

    out_file = tmp_path / "sample.lps"
    d.to_file(out_file)
    reloaded = LpsDict.from_file(out_file)
    assert reloaded.to_string() == d.to_string()
    assert reloaded == d
