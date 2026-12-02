"""Tests for dataclass LPSConvert, LineAttribute, line_field, and ConvertFunction."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Annotated

from lineputscript import (
    CF_Line,
    CF_LPS,
    ConvertFunction,
    ConvertType,
    FInt64,
    LPS,
    LPSConvert,
    Line,
    LineAttribute,
    LpsDocument,
    line_field,
)


class PetMode(Enum):
    HAPPY = 1
    NORMAL = 2
    POOR = 3


@dataclass
class ProxySettings:
    IsEnabled: bool = False
    Protocol: str = "http"
    Address: str = "127.0.0.1:8080"


@dataclass
class SampleConfig:
    Name: str = "Default"
    Port: int = 8080
    Ratio: float = 0.75
    Enabled: bool = True
    Mode: PetMode = PetMode.HAPPY
    Money: FInt64 = FInt64.Zero
    CreatedAt: datetime = datetime(2025, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    Tags: list[str] = field(default_factory=list)
    Scores: dict[str, int] = field(default_factory=dict)
    OptionalNote: str | None = None
    Proxy: ProxySettings = field(default_factory=ProxySettings)
    IgnoredSecret: str = line_field(ignore=True, default="keep_secret")
    Aliased: Annotated[str, LineAttribute(name="CustomAlias", ignore_case=True)] = "hi"


def test_dataclass_full_round_trip() -> None:
    cfg = SampleConfig(
        Name="VPet|Test#1",
        Port=9880,
        Ratio=1.25,
        Enabled=False,
        Mode=PetMode.POOR,
        Money=FInt64.from_double(42.5),
        CreatedAt=datetime(2024, 8, 17, 12, 30, 0, tzinfo=timezone.utc),
        Tags=["alpha", "beta,2", "gamma|3"],
        Scores={"math": 95, "cs": 100},
        OptionalNote=None,
        Proxy=ProxySettings(IsEnabled=True, Protocol="socks5", Address="127.0.0.1:1080"),
        IgnoredSecret="should_not_serialize",
        Aliased="aliased_value",
    )

    # Serialize to LpsDocument
    doc = LPSConvert.serialize_object(cfg)
    assert isinstance(doc, LpsDocument)
    assert not doc.contains_line("IgnoredSecret")
    assert doc.find_line("OptionalNote").info == "/null"
    assert doc.find_line("CustomAlias").info_display == "aliased_value"

    # Deserialize back from LpsDocument
    restored = LPSConvert.deserialize_object(doc, SampleConfig)
    assert restored.Name == cfg.Name
    assert restored.Port == cfg.Port
    assert restored.Ratio == cfg.Ratio
    assert restored.Enabled is False
    assert restored.Mode == PetMode.POOR
    assert restored.Money == cfg.Money
    assert restored.CreatedAt == cfg.CreatedAt
    assert restored.Tags == cfg.Tags
    assert restored.Scores == cfg.Scores
    assert restored.OptionalNote is None
    assert restored.Proxy == cfg.Proxy
    assert restored.IgnoredSecret == "keep_secret"
    assert restored.Aliased == "aliased_value"


def test_serialize_to_single_line_and_ignore_case() -> None:
    cfg = SampleConfig(
        Name="Inline",
        Tags=["x", "y"],
        Scores={"a": 1, "b": 2},
        OptionalNote="present",
        Proxy=ProxySettings(IsEnabled=True, Protocol="https", Address="example.com:443"),
        Aliased="case_val",
    )
    line = LPSConvert.SerializeObject(cfg, "mycfg")
    assert isinstance(line, Line)
    assert line.name == "mycfg"
    # Nested Proxy serialized with deflinename prefix just like C#
    assert line.find("Proxy").info.startswith("deflinename:/!|")

    # Change CustomAlias casing to test ignore_case=True
    alias_sub = line.find("CustomAlias")
    assert alias_sub is not None
    alias_sub.name = "customalias"

    restored = LPSConvert.DeserializeObject(line, SampleConfig)
    assert restored.Name == "Inline"
    assert restored.Tags == ["x", "y"]
    assert restored.Scores == {"a": 1, "b": 2}
    assert restored.OptionalNote == "present"
    assert restored.Proxy == cfg.Proxy
    assert restored.Aliased == "case_val"


def test_strict_opt_in_mode_and_custom_converter() -> None:
    class CsvUpperConverter(ConvertFunction):
        def convert(self, value: list[str]) -> str:
            return ";".join(v.upper() for v in value)

        def convert_back(self, info: str) -> list[str]:
            return [x.lower() for x in info.split(";") if x]

    @dataclass
    class OptInModel:
        Included: int = line_field(default=1)
        Excluded: int = 2
        Custom: list[str] = line_field(
            convert_type=ConvertType.CONVERTER,
            converter=CsvUpperConverter,
            default_factory=list,
        )
        SubDoc: LpsDocument = line_field(
            converter=CF_LPS(),
            default_factory=LpsDocument,
        )
        SubLine: Line = line_field(
            converter=CF_Line(),
            default_factory=Line,
        )

    m = OptInModel(
        Included=10,
        Excluded=99,
        Custom=["foo", "bar"],
        SubDoc=LpsDocument("k#v:|"),
        SubLine=Line("ln#val:|s#1:|"),
    )
    doc = LPSConvert.serialize_object(m, convert_none_line_attribute=False)
    assert doc.contains_line("Included")
    assert not doc.contains_line("Excluded")
    assert doc.find_line("Custom").info == "FOO;BAR"

    back = LPSConvert.deserialize_object(doc, OptInModel, convert_none_line_attribute=False)
    assert back.Included == 10
    assert back.Excluded == 2  # untouched default
    assert back.Custom == ["foo", "bar"]
    assert back.SubDoc.get_line_string("k") == "v"
    assert back.SubLine.get_sub_int("s") == 1
