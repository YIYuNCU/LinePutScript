"""LinePutScript (LPS) Python SDK — hierarchical line-oriented key-value data format."""

from __future__ import annotations

from .converter import (
    CF_Line,
    CF_LPS,
    CF_Sub,
    ConvertFunction,
    ConvertType,
    LineAttribute,
    LPSConvert,
    line_field,
)
from .core import (
    LPS,
    LPS_D,
    Line,
    Line_D,
    LineBase,
    LineDict,
    LpsDict,
    LpsDocument,
    Sub,
    for_each_lps_line,
    lps_string,
)
from .interfaces import ILPS, ILine, ILpsDocument, ISetObject, ISub
from .structure import (
    SetObject,
    SetObjectKind,
    SetObjectValue,
    StringStructure,
    gbol,
    gdat,
    gdbe,
    gflt,
    gi64,
    gint,
    gobj,
    gstr,
)
from .utils import (
    FInt64,
    GetHashCode,
    GetHashCode32,
    TextDeReplace,
    TextReplace,
    fint64,
    get_hash_code,
    get_hash_code32,
    split_limited,
    text_dereplace,
    text_replace,
)

__version__ = "1.1.0"

__all__ = [
    "__version__",
    # Core classes
    "Sub",
    "LineBase",
    "Line",
    "LineDict",
    "Line_D",
    "LPS",
    "LpsDocument",
    "LpsDict",
    "LPS_D",
    "for_each_lps_line",
    "lps_string",
    # Interfaces
    "ISetObject",
    "ISub",
    "ILine",
    "ILpsDocument",
    "ILPS",
    # Structure & typed indexers
    "StringStructure",
    "SetObject",
    "SetObjectKind",
    "SetObjectValue",
    "gobj",
    "gstr",
    "gbol",
    "gint",
    "gi64",
    "gdbe",
    "gdat",
    "gflt",
    # Converter
    "LPSConvert",
    "LineAttribute",
    "line_field",
    "ConvertType",
    "ConvertFunction",
    "CF_LPS",
    "CF_Line",
    "CF_Sub",
    # Utilities
    "FInt64",
    "fint64",
    "text_replace",
    "text_dereplace",
    "TextReplace",
    "TextDeReplace",
    "get_hash_code",
    "get_hash_code32",
    "GetHashCode",
    "GetHashCode32",
    "split_limited",
]
