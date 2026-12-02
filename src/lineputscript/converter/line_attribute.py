"""Field/property metadata annotations matching C# ``LineAttribute`` and ``ConvertType``."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import MISSING, field as dataclass_field
from enum import IntEnum
from typing import Any

from ..core.line import Line
from ..core.line_base import LineBase
from ..core.lps import LPS
from ..core.lps_document import LpsDocument
from ..core.sub import Sub
from ..utils.escaping import text_replace


class ConvertType(IntEnum):
    """Conversion strategy matching C# ``LPSConvert.ConvertType``."""

    DEFAULT = 0
    TO_STRING = 1
    TO_FLOAT = 2
    TO_DATETIME = 3
    TO_ENUM = 4
    TO_ARRAY = 5
    TO_LIST = 6
    TO_DICTIONARY = 7
    CLASS = 8
    CONVERTER = 9

    # C# compatible aliases
    Default = 0
    ToString = 1
    ToFloat = 2
    ToDateTime = 3
    ToEnum = 4
    ToArray = 5
    ToList = 6
    ToDictionary = 7
    Class = 8
    Converter = 9


class ConvertFunction(ABC):
    """Custom converter base class matching C# ``LPSConvert.ConvertFunction``."""

    @abstractmethod
    def convert(self, value: Any) -> str:
        """Convert Python object to storage string."""

    @abstractmethod
    def convert_back(self, info: str) -> Any:
        """Convert de-escaped string back to Python object."""

    # C# compatible aliases
    def Convert(self, value: Any) -> str:
        return self.convert(value)

    def ConvertBack(self, info: str) -> Any:
        return self.convert_back(info)


class CF_LPS(ConvertFunction):
    """Converter for nested ``LPS`` / ``LpsDocument`` / ``LpsDict`` fields."""

    def __init__(self, lps_cls: type[Any] = LpsDocument) -> None:
        self.lps_cls = lps_cls

    def convert(self, value: Any) -> str:
        return text_replace("" if value is None else value.to_string())

    def convert_back(self, info: str) -> Any:
        doc = self.lps_cls()
        doc.load(info)
        return doc


class CF_Line(ConvertFunction):
    """Converter for nested ``Line`` / ``LineDict`` fields."""

    def __init__(self, line_cls: type[LineBase] = Line) -> None:
        self.line_cls = line_cls

    def convert(self, value: Any) -> str:
        return text_replace("" if value is None else value.to_string())

    def convert_back(self, info: str) -> Any:
        line = self.line_cls()
        line.load(info)
        return line


class CF_Sub(ConvertFunction):
    """Converter for nested ``Sub`` fields."""

    def __init__(self, sub_cls: type[Sub] = Sub) -> None:
        self.sub_cls = sub_cls

    def convert(self, value: Any) -> str:
        return text_replace("" if value is None else value.to_string())

    def convert_back(self, info: str) -> Any:
        sub = self.sub_cls()
        sub.load(info)
        return sub


class LineAttribute:
    """Serialization metadata for dataclass fields (port of C# ``LineAttribute``)."""

    __slots__ = (
        "convert_type",
        "converter",
        "name",
        "iline_type",
        "force_to_string",
        "ignore_case",
        "ignore",
        "convert_none_line_attribute",
    )

    def __init__(
        self,
        convert_type: ConvertType = ConvertType.DEFAULT,
        *,
        type: ConvertType | None = None,
        converter: type[ConvertFunction] | ConvertFunction | None = None,
        name: str | None = None,
        iline_type: type[LineBase] | None = None,
        force_to_string: bool = False,
        fource_to_string: bool | None = None,
        ignore_case: bool = False,
        ignore: bool = False,
        convert_none_line_attribute: bool | None = None,
    ) -> None:
        self.convert_type: ConvertType = type if type is not None else convert_type
        self.converter: type[ConvertFunction] | ConvertFunction | None = converter
        self.name: str | None = name
        self.iline_type: type[LineBase] | None = iline_type
        self.force_to_string: bool = (
            fource_to_string if fource_to_string is not None else force_to_string
        )
        self.ignore_case: bool = ignore_case
        self.ignore: bool = ignore
        self.convert_none_line_attribute: bool | None = convert_none_line_attribute

    @classmethod
    def combine(cls, a1: LineAttribute, a2: LineAttribute) -> LineAttribute:
        """Merge two ``LineAttribute`` instances with ``a2`` taking precedence."""
        return cls(
            convert_type=a1.convert_type if a2.convert_type == ConvertType.DEFAULT else a2.convert_type,
            converter=a1.converter if a2.converter is None else a2.converter,
            name=a1.name if a2.name is None else a2.name,
            iline_type=a1.iline_type if a2.iline_type is None else a2.iline_type,
            force_to_string=a2.force_to_string,
            ignore_case=a2.ignore_case,
            ignore=a2.ignore,
            convert_none_line_attribute=(
                a1.convert_none_line_attribute
                if a2.convert_none_line_attribute is None
                else a2.convert_none_line_attribute
            ),
        )

    # C# compatible property aliases
    @property
    def Type(self) -> ConvertType:
        return self.convert_type

    @property
    def Converter(self) -> type[ConvertFunction] | ConvertFunction | None:
        return self.converter

    @property
    def Name(self) -> str | None:
        return self.name

    @property
    def ILineType(self) -> type[LineBase] | None:
        return self.iline_type

    @property
    def FourceToString(self) -> bool:
        return self.force_to_string

    @property
    def IgnoreCase(self) -> bool:
        return self.ignore_case

    @property
    def Ignore(self) -> bool:
        return self.ignore

    @property
    def ConvertNoneLineAttribute(self) -> bool | None:
        return self.convert_none_line_attribute

    Combine = combine


LINE_ATTRIBUTE_KEY = "line_attribute"


def line_field(
    *,
    name: str | None = None,
    convert_type: ConvertType = ConvertType.DEFAULT,
    converter: type[ConvertFunction] | ConvertFunction | None = None,
    iline_type: type[LineBase] | None = None,
    force_to_string: bool = False,
    ignore_case: bool = False,
    ignore: bool = False,
    convert_none_line_attribute: bool | None = None,
    default: Any = MISSING,
    default_factory: Any = MISSING,
    init: bool = True,
    repr: bool = True,
    hash: bool | None = None,
    compare: bool = True,
    metadata: dict[str, Any] | None = None,
) -> Any:
    """Create a ``dataclasses.field`` annotated with a :class:`LineAttribute`.

    Example::

        @dataclass
        class Config:
            port: int = line_field(name="Port", default=8080)
            secret: str = line_field(ignore=True, default="")
    """
    attr = LineAttribute(
        convert_type=convert_type,
        converter=converter,
        name=name,
        iline_type=iline_type,
        force_to_string=force_to_string,
        ignore_case=ignore_case,
        ignore=ignore,
        convert_none_line_attribute=convert_none_line_attribute,
    )
    meta = dict(metadata) if metadata is not None else {}
    meta[LINE_ATTRIBUTE_KEY] = attr

    kwargs: dict[str, Any] = {
        "init": init,
        "repr": repr,
        "hash": hash,
        "compare": compare,
        "metadata": meta,
    }
    if default is not MISSING:
        kwargs["default"] = default
    if default_factory is not MISSING:
        kwargs["default_factory"] = default_factory
    return dataclass_field(**kwargs)


# Ensure LPS is referenced for static analysis
_ = LPS
