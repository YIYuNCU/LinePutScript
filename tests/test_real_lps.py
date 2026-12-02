"""Integration tests using real VPet LPS files (Setting.lps & Save_148644.lps)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pytest

from lineputscript import (
    FInt64,
    LPS,
    LPSConvert,
    Line,
    LpsDict,
    LpsDocument,
    gbol,
    gdat,
    gdbe,
    gflt,
    gi64,
    gint,
    gstr,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"
SETTING_LPS = FIXTURES_DIR / "Setting.lps"
SAVE_LPS = FIXTURES_DIR / "Save_148644.lps"

requires_setting = pytest.mark.skipif(
    not SETTING_LPS.exists(),
    reason="Local Setting.lps fixture not present (ignored by git)",
)
requires_save = pytest.mark.skipif(
    not SAVE_LPS.exists(),
    reason="Local Save_148644.lps fixture not present (ignored by git)",
)


def _normalize_lps_text(raw: str) -> str:
    s = raw.lstrip("\ufeff").replace("\r", "")
    lines = [ln for ln in s.split("\n") if ln]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Setting.lps tests
# ---------------------------------------------------------------------------


@requires_setting
def test_setting_lps_lossless_round_trip() -> None:
    raw = SETTING_LPS.read_text(encoding="utf-8")
    doc = LPS.from_file(SETTING_LPS)

    assert doc.count == 60
    assert doc.to_string() == _normalize_lps_text(raw)
    # Cross-verified against lineputscript-js / C# LinePutScript
    assert doc.get_long_hash_code() == -8735560563243374254
    assert doc.get_hash_code() == 1643620690
    assert doc.length == 25407

    # Also verify LpsDocument & LpsDict parse without error
    cursor_doc = LpsDocument.from_file(SETTING_LPS)
    assert cursor_doc.count == 60
    assert cursor_doc.get_long_hash_code() == doc.get_long_hash_code()

    dict_doc = LpsDict.from_file(SETTING_LPS)
    assert dict_doc.contains_line("gameconfig")
    assert dict_doc.contains_line("VPetTTS")


@requires_setting
def test_setting_lps_gameconfig_workshop_filehash() -> None:
    doc = LPS.from_file(SETTING_LPS)

    # Top-level scalar lines via gobj typed indexers
    assert doc[gbol("debug")] is True
    assert doc[gi64("steamid")] > 0
    assert doc[gstr("theme")] == "default"
    assert doc[gint("bakupsave")] == 20

    # gameconfig sub fields
    gc = doc.find_line("gameconfig")
    assert gc is not None
    assert gc[gint("resolution")] == 600
    assert gc[gbol("startboot")] is True
    assert gc[gbol("autobuy")] is False
    assert gc[gstr("petgraph")] == "vup"
    assert gc[gdbe("musicmax")] == pytest.approx(0.8)
    assert gc[gdbe("opacity")] == pytest.approx(0.7000000000000001)
    assert gc.GetInt("presslength") == 300

    # workshop comma-separated sub infos
    ws = doc.find_line("workshop")
    assert ws is not None
    assert ws.count > 40
    first_mod = ws.first_sub()
    assert first_mod is not None
    infos = first_mod.get_infos()
    assert len(infos) == 2
    assert infos[0] == "3025836630"
    assert infos[1] == "76561198107161130"

    # filehash signed 64-bit hashes (both negative and positive)
    fh = doc.find_line("filehash")
    assert fh is not None
    assert fh.count > 40
    assert fh[gi64("3398697760")] == -7984672699431101695
    assert fh[gi64("3664863268")] == 7103517221617947793


@requires_setting
def test_setting_lps_vpet_tts_nested_dataclass_deserialization() -> None:
    @dataclass
    class ProxyConfig:
        IsEnabled: bool = False
        FollowSystemProxy: bool = False
        Protocol: str = ""
        Address: str = ""
        ForAllAPI: bool = False
        ForTTS: bool = False

    @dataclass
    class OpenAIConfig:
        ApiKey: str = ""
        BaseUrl: str = ""
        Model: str = ""
        Voice: str = ""
        Format: str = ""

    @dataclass
    class VPetTTSConfig:
        Enable: bool = False
        Provider: str = ""
        Volume: int = 0
        Speed: float = 1.0
        EnableCache: bool = False
        RequestTimeout: int = 0
        Proxy: ProxyConfig = field(default_factory=ProxyConfig)
        OpenAI: OpenAIConfig = field(default_factory=OpenAIConfig)
        BlockedPlugins: list[str] = field(default_factory=list)

    doc = LPS.from_file(SETTING_LPS)
    tts_line = doc.find_line("VPetTTS")
    assert tts_line is not None

    cfg = LPSConvert.deserialize_object(tts_line, VPetTTSConfig)
    assert cfg.Enable is True
    assert cfg.Provider == "Free"
    assert cfg.Volume == 100
    assert cfg.Speed == pytest.approx(1.9994642857142861)
    assert cfg.RequestTimeout == 30
    assert cfg.Proxy.IsEnabled is False
    assert cfg.Proxy.Protocol == "http"
    assert cfg.Proxy.Address == "127.0.0.1:8080"
    assert cfg.Proxy.ForTTS is True
    assert cfg.OpenAI.BaseUrl == "https://api.openai.com/v1"
    assert cfg.OpenAI.Model == "tts-1"
    assert cfg.OpenAI.Voice == "alloy"
    assert "AutoBuy" in cfg.BlockedPlugins
    assert "VpetAPI" in cfg.BlockedPlugins


# ---------------------------------------------------------------------------
# Save_148644.lps tests
# ---------------------------------------------------------------------------


@requires_save
def test_save_lps_lossless_round_trip() -> None:
    raw = SAVE_LPS.read_text(encoding="utf-8")
    doc = LPS.from_file(SAVE_LPS)

    assert doc.count == 46
    assert doc.to_string() == _normalize_lps_text(raw)
    # Cross-verified against lineputscript-js / C# LinePutScript
    assert doc.get_long_hash_code() == 6373664941524443318
    assert doc.get_hash_code() == -991108938
    assert doc.length == 41399


@requires_save
def test_save_lps_birthday_vpet_fint64_and_statistics() -> None:
    doc = LPS.from_file(SAVE_LPS)

    # birthday ticks -> 2023-08-17 00:00:00 UTC
    bday = doc[gdat("birthday")]
    assert bday == datetime(2023, 8, 17, 0, 0, 0, tzinfo=timezone.utc)
    assert doc.find_line("birthday").get_integer64() == 638278272000000000

    # buytime timestamps
    buytime = doc.find_line("buytime")
    assert buytime is not None
    assert buytime.count > 100
    earth_time = buytime[gdat("地球")]
    assert earth_time.year == 2023

    # vpet line with FInt64 stats
    vpet = doc.find_line("vpet")
    assert vpet is not None
    assert vpet[gstr("name")] == "喵娘"
    assert vpet[gstr("hostname")] == "依云"
    assert vpet[gint("Level")] == 789
    assert vpet[gstr("mode")] == "Happy"
    assert vpet[gflt("money")] == FInt64.from_long(413992434435691)
    assert vpet[gflt("money")].to_double() == pytest.approx(413992.434435691)
    assert vpet[gflt("strength")].to_double() == pytest.approx(695.0)
    assert vpet[gflt("health")].to_double() == pytest.approx(100.0)
    assert vpet[gflt("likability")].to_double() == pytest.approx(7980.0)

    # statistics line with hundreds of counters
    stats = doc.find_line("statistics")
    assert stats is not None
    assert stats.count > 150
    assert stats[gint("buy_1L纯净水")] == 49
    assert stats[gint("buy_白砂糖")] == 92


@requires_save
def test_save_lps_items_escaping_and_nulls() -> None:
    doc = LPS.from_file(SAVE_LPS)

    @dataclass
    class InventoryItem:
        name: str = ""
        itemtype: str = ""
        Price: int = 0
        Desc: str = ""
        Count: int = 0
        CanUse: bool = False
        Star: bool = False
        IsSingle: bool = False
        Visibility: bool = True
        Image: str | None = None

    item5 = doc.find_line("item5")
    assert item5 is not None
    parsed5 = LPSConvert.deserialize_object(item5, InventoryItem)
    assert parsed5.name == "每日礼包"
    assert parsed5.Price == 15
    assert parsed5.Count == 154
    assert parsed5.CanUse is True
    assert parsed5.Image is None  # /null -> None
    assert "," in parsed5.Desc  # /com decoded to ,

    item13 = doc.find_line("item13")
    assert item13 is not None
    parsed13 = LPSConvert.deserialize_object(item13, InventoryItem)
    assert parsed13.name == "TravelPet:Scooter"
    assert parsed13.Image == "Scooter"
    assert "\n" in parsed13.Desc  # /n decoded to newline


@requires_save
def test_save_lps_deeply_nested_travelpet_and_hash() -> None:
    doc = LPS.from_file(SAVE_LPS)

    # travelpet_save contains a multi-level escaped nested LPS document in its info
    travel_line = doc.find_line("travelpet_save")
    assert travel_line is not None

    # Unwrap level 1: nested LPS document inside travelpet_save.info_display
    nested_lps = LPS(travel_line.info_display)
    assert nested_lps.contains_line("VisitedDestinations")
    assert nested_lps.contains_line("House")

    @dataclass
    class RoomInfo:
        Id: str = ""
        Name: str = ""
        X: int = 0
        Y: int = 0
        InteriorWidth: int = 0
        InteriorHeight: int = 0
        ShellId: str | None = None

    @dataclass
    class HouseInfo:
        Id: str = ""
        Name: str = ""
        Rooms: list[RoomInfo] = field(default_factory=list)

    house_line = nested_lps.find_line("House")
    assert house_line is not None
    house = LPSConvert.deserialize_object(house_line, HouseInfo)
    assert house.Id == "house"
    assert house.Name == "旅行小屋"
    assert len(house.Rooms) == 2
    assert house.Rooms[0].Name == "客厅"
    assert house.Rooms[0].X == 0
    assert house.Rooms[0].InteriorWidth == 12
    assert house.Rooms[0].ShellId is None
    assert house.Rooms[1].Name == "卧室"
    assert house.Rooms[1].X == 16

    # Verify deeply nested Trip object (3+ levels of escaping, dicts, nested Result & TotalChanges)
    @dataclass
    class TripChanges:
        Strength: float = 0.0
        Money: float = 0.0
        Feeling: float = 0.0

    @dataclass
    class TripResult:
        Title: str = ""
        Text: str = ""
        Success: bool = False
        Applied: bool = False
        ReturnedItems: dict[str, int] = field(default_factory=dict)
        ReturnedFoods: dict[str, int] = field(default_factory=dict)

    @dataclass
    class TripInfo:
        Id: str = ""
        State: str = ""
        DestinationId: str = ""
        Mood: str = ""
        PausedUtc: datetime | None = None
        GainedItems: dict[str, int] = field(default_factory=dict)
        TotalChanges: TripChanges = field(default_factory=TripChanges)
        Result: TripResult = field(default_factory=TripResult)

    trip_line = nested_lps.find_line("Trip")
    assert trip_line is not None
    trip = LPSConvert.deserialize_object(trip_line, TripInfo)
    assert trip.Id == "c13f8850927045f58e3916f33db8910b"
    assert trip.State == "Idle"
    assert trip.DestinationId == "destination_Dreamland"
    assert trip.Mood == "Happy"
    assert trip.PausedUtc is None
    assert trip.GainedItems == {
        "Fantasy_Kotatsu": 1,
        "Showroom_MonaLisa": 1,
        "Fantasy_FloorCushion": 1,
        "Hunger_DryingRack": 1,
    }
    assert trip.TotalChanges.Strength == -60.0
    assert trip.TotalChanges.Money == pytest.approx(775.2023511819763)
    assert trip.Result.Title == "普通结局"
    assert trip.Result.Applied is True
    assert trip.Result.ReturnedItems == {"Scooter": 1}
    assert trip.Result.ReturnedFoods["仙跳墙"] == 1
    assert trip.Result.ReturnedFoods["奶茶"] == 1

    # Check hash line at the end of Save_148644.lps
    hash_line = doc.find_line("hash")
    assert hash_line is not None
    assert hash_line.get_integer64() == 4634992977431580539
    assert hash_line[gint("ver")] == 2
