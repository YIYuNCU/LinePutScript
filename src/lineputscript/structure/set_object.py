"""Dynamically-typed value container matching C# ``LinePutScript.SetObject``."""

from __future__ import annotations

from datetime import datetime
from enum import IntEnum
from typing import Union

from ..utils.fint64 import FInt64
from ..utils.numeric import (
    INT32_MAX,
    INT32_MIN,
    date_to_ticks,
    double_to_int32,
    double_to_int64,
    format_date_time,
    format_double,
    max_date,
    min_date,
    ticks_to_date,
    try_parse_date_strict,
    try_parse_double,
    try_parse_int32,
    try_parse_int64,
    wrap_int32,
    wrap_int64,
)


class SetObjectKind(IntEnum):
    """Value kinds a ``SetObject`` can hold."""

    STRING = 0
    INT = 1
    LONG = 2
    DOUBLE = 3
    FLOAT = 4
    BOOLEAN = 5
    DATETIME = 6

    # C# / JS compatible aliases
    String = 0
    Int = 1
    Long = 2
    Double = 3
    Float = 4
    Boolean = 5
    DateTime = 6


SetObjectValue = Union[str, int, float, bool, datetime, FInt64]


# ---------------------------------------------------------------------------
# String -> typed converters (C# SetObject strTo table).
# Used directly by Sub so text-parsed values do not allocate a SetObject.
# ---------------------------------------------------------------------------


def str_to_int(text: str) -> int:
    """Parse int32 -> int64 (wrapped) -> double (truncated) -> datetime ticks; else 0."""
    i = try_parse_int32(text)
    if i is not None:
        return i
    l_val = try_parse_int64(text)
    if l_val is not None:
        return wrap_int32(l_val)
    d = try_parse_double(text)
    if d is not None:
        return double_to_int32(d)
    dt = try_parse_date_strict(text)
    return 0 if dt is None else wrap_int32(date_to_ticks(dt))


def str_to_int64(text: str) -> int:
    """Parse int64 -> double (truncated) -> datetime ticks; else 0."""
    l_val = try_parse_int64(text)
    if l_val is not None:
        return l_val
    d = try_parse_double(text)
    if d is not None:
        return double_to_int64(d)
    dt = try_parse_date_strict(text)
    return 0 if dt is None else date_to_ticks(dt)


def str_to_double(text: str) -> float:
    """Parse double; else 0.0."""
    d = try_parse_double(text)
    return 0.0 if d is None else d


def str_to_date(text: str) -> datetime:
    """Parse ticks (int64) -> strict date string -> ISO string; else DateTime.MinValue."""
    l_val = try_parse_int64(text)
    if l_val is not None:
        return ticks_to_date(l_val)
    dt = try_parse_date_strict(text)
    if dt is not None:
        return dt
    stripped = text.strip()
    if any(ch.isdigit() for ch in stripped):
        try:
            parsed = datetime.fromisoformat(stripped.replace("Z", "+00:00"))
            return parsed
        except ValueError:
            pass
    return min_date()


def str_to_bool(text: str) -> bool:
    """Parse bool like C# SetObject: ``'true'``, ``'t'``, ``'1'`` (case-insensitive) -> True."""
    if not text or len(text) > 4:
        return False
    t = text.lower()
    return t in ("true", "1", "t")


class SetObject:
    """Holds one typed value and converts between kinds on demand (port of C# ``SetObject``)."""

    __slots__ = ("kind", "value")

    kind: SetObjectKind
    value: SetObjectValue

    def __init__(self, value: SetObjectValue = "") -> None:
        self.kind = SetObjectKind.STRING
        self.value = ""
        self.set_value(value)

    # ---- factories ----------------------------------------------------------

    @classmethod
    def from_string(cls, value: str) -> SetObject:
        return cls(value)

    @classmethod
    def from_int(cls, value: int) -> SetObject:
        o = cls()
        o.set_integer(value)
        return o

    @classmethod
    def from_int64(cls, value: int) -> SetObject:
        o = cls()
        o.set_integer64(value)
        return o

    @classmethod
    def from_double(cls, value: float) -> SetObject:
        o = cls()
        o.set_double(value)
        return o

    @classmethod
    def from_float(cls, value: FInt64) -> SetObject:
        o = cls()
        o.set_float(value)
        return o

    @classmethod
    def from_boolean(cls, value: bool) -> SetObject:
        o = cls()
        o.set_boolean(value)
        return o

    @classmethod
    def from_date_time(cls, value: datetime) -> SetObject:
        o = cls()
        o.set_date_time(value)
        return o

    # ---- setters ------------------------------------------------------------

    def set_value(self, value: SetObjectValue) -> None:
        """Store a value, inferring its ``SetObjectKind`` from its Python type."""
        if isinstance(value, str):
            self.set_string(value)
        elif isinstance(value, bool):
            self.set_boolean(value)
        elif isinstance(value, int):
            if INT32_MIN <= value <= INT32_MAX:
                self.set_integer(value)
            else:
                self.set_integer64(value)
        elif isinstance(value, float):
            self.set_double(value)
        elif isinstance(value, datetime):
            self.set_date_time(value)
        elif isinstance(value, FInt64):
            self.set_float(value)
        else:
            self.set_string(str(value))

    def set_string(self, value: str) -> None:
        self.kind = SetObjectKind.STRING
        self.value = value

    def set_integer(self, value: int) -> None:
        self.kind = SetObjectKind.INT
        self.value = wrap_int32(int(value))

    def set_integer64(self, value: int) -> None:
        self.kind = SetObjectKind.LONG
        self.value = wrap_int64(int(value))

    def set_double(self, value: float) -> None:
        self.kind = SetObjectKind.DOUBLE
        self.value = float(value)

    def set_float(self, value: FInt64) -> None:
        self.kind = SetObjectKind.FLOAT
        self.value = value if isinstance(value, FInt64) else FInt64.from_object(value)

    def set_date_time(self, value: datetime) -> None:
        self.kind = SetObjectKind.DATETIME
        self.value = value

    def set_boolean(self, value: bool) -> None:
        self.kind = SetObjectKind.BOOLEAN
        self.value = bool(value)

    # ---- getters ------------------------------------------------------------

    def get_store_string(self) -> str:
        """Text representation written to LPS files."""
        k = self.kind
        v = self.value
        if k == SetObjectKind.STRING:
            return v  # type: ignore[return-value]
        if k == SetObjectKind.INT or k == SetObjectKind.LONG:
            return str(v)
        if k == SetObjectKind.DOUBLE:
            return format_double(v)  # type: ignore[arg-type]
        if k == SetObjectKind.FLOAT:
            return v.to_store_string()  # type: ignore[union-attr]
        if k == SetObjectKind.BOOLEAN:
            return "True" if v else "False"
        return str(date_to_ticks(v))  # type: ignore[arg-type]

    def get_string(self) -> str:
        """Human-readable text representation (DateTime formatted, FInt64 as decimal)."""
        k = self.kind
        v = self.value
        if k == SetObjectKind.STRING:
            return v  # type: ignore[return-value]
        if k == SetObjectKind.INT or k == SetObjectKind.LONG:
            return str(v)
        if k == SetObjectKind.DOUBLE:
            return format_double(v)  # type: ignore[arg-type]
        if k == SetObjectKind.FLOAT:
            return v.to_string()  # type: ignore[union-attr]
        if k == SetObjectKind.BOOLEAN:
            return "True" if v else "False"
        return format_date_time(v)  # type: ignore[arg-type]

    def get_integer(self) -> int:
        k = self.kind
        v = self.value
        if k == SetObjectKind.STRING:
            return str_to_int(v)  # type: ignore[arg-type]
        if k == SetObjectKind.INT:
            return v  # type: ignore[return-value]
        if k == SetObjectKind.LONG:
            return wrap_int32(v)  # type: ignore[arg-type]
        if k == SetObjectKind.DOUBLE:
            return double_to_int32(v)  # type: ignore[arg-type]
        if k == SetObjectKind.FLOAT:
            return double_to_int32(v.to_double())  # type: ignore[union-attr]
        if k == SetObjectKind.BOOLEAN:
            return 1 if v else 0
        return wrap_int32(date_to_ticks(v))  # type: ignore[arg-type]

    def get_integer64(self) -> int:
        k = self.kind
        v = self.value
        if k == SetObjectKind.STRING:
            return str_to_int64(v)  # type: ignore[arg-type]
        if k == SetObjectKind.INT or k == SetObjectKind.LONG:
            return v  # type: ignore[return-value]
        if k == SetObjectKind.DOUBLE:
            return double_to_int64(v)  # type: ignore[arg-type]
        if k == SetObjectKind.FLOAT:
            return double_to_int64(v.to_double())  # type: ignore[union-attr]
        if k == SetObjectKind.BOOLEAN:
            return 1 if v else 0
        return date_to_ticks(v)  # type: ignore[arg-type]

    def get_double(self) -> float:
        k = self.kind
        v = self.value
        if k == SetObjectKind.STRING:
            return str_to_double(v)  # type: ignore[arg-type]
        if k == SetObjectKind.INT or k == SetObjectKind.LONG:
            return float(v)  # type: ignore[arg-type]
        if k == SetObjectKind.DOUBLE:
            return v  # type: ignore[return-value]
        if k == SetObjectKind.FLOAT:
            return v.to_double()  # type: ignore[union-attr]
        if k == SetObjectKind.BOOLEAN:
            return 1.0 if v else 0.0
        return float(date_to_ticks(v))  # type: ignore[arg-type]

    def get_float(self) -> FInt64:
        k = self.kind
        v = self.value
        if k == SetObjectKind.STRING:
            return FInt64.parse(v)  # type: ignore[arg-type]
        if k == SetObjectKind.INT or k == SetObjectKind.LONG:
            return FInt64.from_double(float(v))  # type: ignore[arg-type]
        if k == SetObjectKind.DOUBLE:
            return FInt64.from_double(v)  # type: ignore[arg-type]
        if k == SetObjectKind.FLOAT:
            return v  # type: ignore[return-value]
        if k == SetObjectKind.BOOLEAN:
            return FInt64.One if v else FInt64.Zero
        return FInt64.from_double(float(date_to_ticks(v)))  # type: ignore[arg-type]

    def get_date_time(self) -> datetime:
        k = self.kind
        v = self.value
        if k == SetObjectKind.STRING:
            return str_to_date(v)  # type: ignore[arg-type]
        if k == SetObjectKind.INT or k == SetObjectKind.LONG:
            return ticks_to_date(v)  # type: ignore[arg-type]
        if k == SetObjectKind.DOUBLE:
            return ticks_to_date(double_to_int64(v))  # type: ignore[arg-type]
        if k == SetObjectKind.FLOAT:
            return ticks_to_date(double_to_int64(v.to_double()))  # type: ignore[union-attr]
        if k == SetObjectKind.BOOLEAN:
            return max_date() if v else min_date()
        return v  # type: ignore[return-value]

    def get_boolean(self) -> bool:
        k = self.kind
        v = self.value
        if k == SetObjectKind.STRING:
            return str_to_bool(v)  # type: ignore[arg-type]
        if k == SetObjectKind.INT or k == SetObjectKind.LONG or k == SetObjectKind.DOUBLE:
            return v >= 1  # type: ignore[operator]
        if k == SetObjectKind.FLOAT:
            return v.to_boolean()  # type: ignore[union-attr]
        if k == SetObjectKind.BOOLEAN:
            return v  # type: ignore[return-value]
        return date_to_ticks(v) >= 1  # type: ignore[arg-type]

    # ---- clone / comparison -------------------------------------------------

    def clone(self) -> SetObject:
        copy = SetObject()
        copy.kind = self.kind
        copy.value = self.value
        return copy

    def equals(self, other: object) -> bool:
        if isinstance(other, SetObject):
            return self.get_store_string() == other.get_store_string()
        if isinstance(other, str):
            return self.get_string() == other or self.get_store_string() == other
        if isinstance(other, bool):
            return self.get_boolean() == other
        if isinstance(other, int):
            return self.get_integer64() == other
        if isinstance(other, float):
            return self.get_double() == other
        if isinstance(other, datetime):
            return date_to_ticks(self.get_date_time()) == date_to_ticks(other)
        if isinstance(other, FInt64):
            return self.get_float().equals(other)
        return False

    def compare_to(self, other: SetObject) -> int:
        a = self.get_store_string()
        b = other.get_store_string()
        return -1 if a < b else (1 if a > b else 0)

    def to_string(self) -> str:
        return self.get_string()

    def __eq__(self, other: object) -> bool:
        return self.equals(other)

    def __str__(self) -> str:
        return self.get_string()

    def __repr__(self) -> str:
        return f"SetObject({self.value!r}, kind={self.kind.name})"

    # ---- C# compatible aliases ----------------------------------------------

    @property
    def Value(self) -> SetObjectValue:
        return self.value

    @Value.setter
    def Value(self, val: SetObjectValue) -> None:
        self.set_value(val)

    FromString = from_string
    FromInt = from_int
    FromInt64 = from_int64
    FromDouble = from_double
    FromFloat = from_float
    FromBoolean = from_boolean
    FromDateTime = from_date_time
    SetValue = set_value
    SetString = set_string
    SetInteger = set_integer
    SetInteger64 = set_integer64
    SetDouble = set_double
    SetFloat = set_float
    SetDateTime = set_date_time
    SetBoolean = set_boolean
    GetStoreString = get_store_string
    GetString = get_string
    GetInteger = get_integer
    GetInteger64 = get_integer64
    GetDouble = get_double
    GetFloat = get_float
    GetDateTime = get_date_time
    GetBoolean = get_boolean
    Clone = clone
    Equals = equals
    CompareTo = compare_to
    ToString = to_string
