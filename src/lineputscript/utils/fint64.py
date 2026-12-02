"""Fixed-precision 64-bit decimal (``FInt64``) matching C# ``LinePutScript.FInt64``."""

from __future__ import annotations

import math
from typing import Any, ClassVar

from .numeric import (
    INT64_MAX,
    INT64_MIN,
    double_to_int64,
    format_double,
    trunc_div,
    try_parse_double,
    try_parse_int64,
    wrap_int64,
)

_ANCHOR = 1_000_000_000
_ANCHORD = 1_000_000_000.0
_NAN_VALUE = INT64_MAX - 1
_NEG_INF_VALUE = INT64_MIN + 1
_POS_INF_VALUE = INT64_MAX


class FInt64:
    """Fixed-precision decimal stored in a signed 64-bit integer (9 fractional digits).

    Port of C# ``LinePutScript.FInt64``: all arithmetic wraps like unchecked
    64-bit ``long``, and division / double casts truncate toward zero.
    """

    __slots__ = ("m_value",)

    Anchor: ClassVar[int] = _ANCHOR
    Anchord: ClassVar[float] = _ANCHORD

    MinValue: ClassVar[FInt64]
    MaxValue: ClassVar[FInt64]
    NaN: ClassVar[FInt64]
    NegativeInfinity: ClassVar[FInt64]
    PositiveInfinity: ClassVar[FInt64]
    Zero: ClassVar[FInt64]
    One: ClassVar[FInt64]
    NegativeOne: ClassVar[FInt64]
    NegativeZero: ClassVar[FInt64]
    E: ClassVar[FInt64]
    Pi: ClassVar[FInt64]
    AdditiveIdentity: ClassVar[FInt64]
    MultiplicativeIdentity: ClassVar[FInt64]

    m_value: int

    def __init__(self, value: int | float | FInt64 = 0) -> None:
        if isinstance(value, FInt64):
            raw = value.m_value
        elif isinstance(value, float):
            if math.isnan(value):
                raw = _NAN_VALUE
            elif value == float("inf"):
                raw = _POS_INF_VALUE
            elif value == float("-inf"):
                raw = _NEG_INF_VALUE
            else:
                raw = double_to_int64(value * _ANCHORD)
        elif isinstance(value, int) and not isinstance(value, bool):
            raw = wrap_int64(value)
        else:
            raise TypeError(f"Unsupported type for FInt64: {type(value).__name__}")
        object.__setattr__(self, "m_value", raw)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("FInt64 is immutable")

    # ---- factories ----------------------------------------------------------

    @classmethod
    def from_long(cls, value: int) -> FInt64:
        """Create from the raw underlying 64-bit integer (unscaled)."""
        return cls(wrap_int64(value))

    @classmethod
    def from_double(cls, value: float) -> FInt64:
        """Create from a float (``(long)(value * Anchord)``)."""
        if math.isnan(value):
            return cls.NaN
        if value == float("inf"):
            return cls.PositiveInfinity
        if value == float("-inf"):
            return cls.NegativeInfinity
        return cls(double_to_int64(value * _ANCHORD))

    @classmethod
    def from_number(cls, value: int | float) -> FInt64:
        """Create from a numeric value (scaled by Anchor)."""
        return cls.from_double(float(value))

    @classmethod
    def from_int(cls, value: int) -> FInt64:
        """Create from an integer value (scaled by Anchor)."""
        return cls(wrap_int64(int(value) * _ANCHOR))

    @classmethod
    def from_object(cls, value: Any) -> FInt64:
        """Convert an arbitrary Python value to ``FInt64``."""
        if isinstance(value, FInt64):
            return value
        if isinstance(value, bool):
            return cls.NaN
        if isinstance(value, int):
            if abs(value) <= 2147483647:
                return cls.from_int(value)
            return cls.from_long(value)
        if isinstance(value, float):
            return cls.from_double(value)
        if isinstance(value, str):
            return cls.parse(value)
        return cls.NaN

    @classmethod
    def parse(cls, s: str | None) -> FInt64:
        """Parse a string: plain integer is treated as raw ``m_value``; otherwise double."""
        if s is None:
            return cls.NaN
        raw = try_parse_int64(s)
        if raw is not None:
            return cls(raw)
        d = try_parse_double(s)
        if d is not None:
            return cls.from_double(d)
        return cls.NaN

    @classmethod
    def try_parse(cls, s: str | None) -> tuple[bool, FInt64]:
        """Try parsing ``s``; returns ``(success, value)``."""
        if s is None:
            return (False, cls.Zero)
        parsed = cls.parse(s)
        if parsed.is_nan():
            return (False, cls.Zero)
        return (True, parsed)

    # ---- conversions --------------------------------------------------------

    def to_double(self) -> float:
        if self.m_value == _NAN_VALUE:
            return float("nan")
        if self.m_value == _POS_INF_VALUE:
            return float("inf")
        if self.m_value == _NEG_INF_VALUE:
            return float("-inf")
        return self.m_value / _ANCHORD

    def to_store_string(self) -> str:
        return str(self.m_value)

    def to_string(self) -> str:
        if self.m_value == _NAN_VALUE:
            return "NaN"
        return format_double(self.m_value / _ANCHORD)

    def to_boolean(self) -> bool:
        return self.m_value > _ANCHOR

    def to_int32(self) -> int:
        if self.is_nan():
            return 0
        return int(math.trunc(self.m_value / _ANCHORD))

    def to_int64(self) -> int:
        return trunc_div(self.m_value, _ANCHOR)

    # ---- predicates ---------------------------------------------------------

    def is_nan(self) -> bool:
        return self.m_value == _NAN_VALUE

    def is_negative_infinity(self) -> bool:
        return self.m_value == _NEG_INF_VALUE

    def is_positive_infinity(self) -> bool:
        return self.m_value == _POS_INF_VALUE

    def is_finite(self) -> bool:
        v = self.m_value
        return v != _NAN_VALUE and v != _NEG_INF_VALUE and v != _POS_INF_VALUE

    def is_infinity(self) -> bool:
        return self.is_positive_infinity() or self.is_negative_infinity()

    def is_negative(self) -> bool:
        return self.m_value < 0

    def is_normal(self) -> bool:
        return self.m_value != 0 and self.is_finite()

    # ---- arithmetic ---------------------------------------------------------

    def add(self, other: FInt64) -> FInt64:
        return FInt64(wrap_int64(self.m_value + other.m_value))

    def sub(self, other: FInt64) -> FInt64:
        return FInt64(wrap_int64(self.m_value - other.m_value))

    def mul(self, other: FInt64) -> FInt64:
        prod = wrap_int64(trunc_div(self.m_value, 1000) * trunc_div(other.m_value, 1000))
        return FInt64(trunc_div(prod, 1000))

    def div(self, other: FInt64) -> FInt64:
        scaled = wrap_int64(self.m_value * 100000)
        return FInt64(wrap_int64(trunc_div(scaled, other.m_value) * 10000))

    def add_double(self, other: float) -> FInt64:
        return FInt64(wrap_int64(self.m_value + double_to_int64(other * _ANCHORD)))

    def sub_double(self, other: float) -> FInt64:
        return FInt64(wrap_int64(self.m_value - double_to_int64(other * _ANCHORD)))

    def mul_double(self, other: float) -> FInt64:
        return FInt64(double_to_int64(self.m_value * other))

    def div_double(self, other: float) -> FInt64:
        return FInt64(double_to_int64(self.m_value / other))

    def negate(self) -> FInt64:
        return FInt64(wrap_int64(-self.m_value))

    def increment(self) -> FInt64:
        return FInt64(wrap_int64(self.m_value + _ANCHOR))

    def decrement(self) -> FInt64:
        return FInt64(wrap_int64(self.m_value - _ANCHOR))

    # ---- bitwise ------------------------------------------------------------

    def bit_and(self, other: FInt64) -> FInt64:
        return FInt64(wrap_int64(self.m_value & other.m_value))

    def bit_or(self, other: FInt64) -> FInt64:
        return FInt64(wrap_int64(self.m_value | other.m_value))

    def bit_xor(self, other: FInt64) -> FInt64:
        return FInt64(wrap_int64(self.m_value ^ other.m_value))

    def bit_not(self) -> FInt64:
        return FInt64(wrap_int64(~self.m_value))

    # ---- comparison ---------------------------------------------------------

    def compare_to(self, other: FInt64) -> int:
        if self.is_nan():
            return -1
        if other.is_nan():
            return 1
        if self.m_value < other.m_value:
            return -1
        if self.m_value > other.m_value:
            return 1
        return 0

    def equals(self, other: object) -> bool:
        if not isinstance(other, FInt64):
            return False
        if self.is_nan() or other.is_nan():
            return False
        return self.m_value == other.m_value

    # ---- Python dunder operators --------------------------------------------

    def __add__(self, other: FInt64 | int | float) -> FInt64:
        if isinstance(other, FInt64):
            return self.add(other)
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.add_double(float(other))
        return NotImplemented

    def __radd__(self, other: int | float) -> FInt64:
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return FInt64.from_double(float(other)).add(self)
        return NotImplemented

    def __sub__(self, other: FInt64 | int | float) -> FInt64:
        if isinstance(other, FInt64):
            return self.sub(other)
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.sub_double(float(other))
        return NotImplemented

    def __rsub__(self, other: int | float) -> FInt64:
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return FInt64.from_double(float(other)).sub(self)
        return NotImplemented

    def __mul__(self, other: FInt64 | int | float) -> FInt64:
        if isinstance(other, FInt64):
            return self.mul(other)
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.mul_double(float(other))
        return NotImplemented

    def __rmul__(self, other: int | float) -> FInt64:
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.mul_double(float(other))
        return NotImplemented

    def __truediv__(self, other: FInt64 | int | float) -> FInt64:
        if isinstance(other, FInt64):
            return self.div(other)
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.div_double(float(other))
        return NotImplemented

    def __rtruediv__(self, other: int | float) -> FInt64:
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return FInt64.from_double(float(other)).div(self)
        return NotImplemented

    def __neg__(self) -> FInt64:
        return self.negate()

    def __pos__(self) -> FInt64:
        return self

    def __and__(self, other: FInt64) -> FInt64:
        if isinstance(other, FInt64):
            return self.bit_and(other)
        return NotImplemented

    def __or__(self, other: FInt64) -> FInt64:
        if isinstance(other, FInt64):
            return self.bit_or(other)
        return NotImplemented

    def __xor__(self, other: FInt64) -> FInt64:
        if isinstance(other, FInt64):
            return self.bit_xor(other)
        return NotImplemented

    def __invert__(self) -> FInt64:
        return self.bit_not()

    def __lt__(self, other: object) -> bool:
        if isinstance(other, FInt64):
            return self.m_value < other.m_value
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.to_double() < other
        return NotImplemented

    def __le__(self, other: object) -> bool:
        if isinstance(other, FInt64):
            return self.m_value <= other.m_value
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.to_double() <= other
        return NotImplemented

    def __gt__(self, other: object) -> bool:
        if isinstance(other, FInt64):
            return self.m_value > other.m_value
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.to_double() > other
        return NotImplemented

    def __ge__(self, other: object) -> bool:
        if isinstance(other, FInt64):
            return self.m_value >= other.m_value
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return self.to_double() >= other
        return NotImplemented

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FInt64):
            return self.equals(other)
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return not self.is_nan() and self.to_double() == other
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.m_value)

    def __float__(self) -> float:
        return self.to_double()

    def __int__(self) -> int:
        return self.to_int64()

    def __bool__(self) -> bool:
        return self.to_boolean()

    def __str__(self) -> str:
        return self.to_string()

    def __repr__(self) -> str:
        return f"FInt64({self.to_string()})"

    # ---- static helpers & C# compatible aliases -----------------------------

    @staticmethod
    def IsFinite(d: FInt64) -> bool:
        return d.is_finite()

    @staticmethod
    def IsInfinity(d: FInt64) -> bool:
        return d.is_infinity()

    @staticmethod
    def IsNaN(d: FInt64) -> bool:
        return d.is_nan()

    @staticmethod
    def IsNegative(d: FInt64) -> bool:
        return d.is_negative()

    @staticmethod
    def IsNormal(d: FInt64) -> bool:
        return d.is_normal()

    FromLong = from_long
    FromDouble = from_double
    FromNumber = from_number
    FromInt = from_int
    FromNumberInt = from_int
    FromNumberLong = from_int
    FromObject = from_object
    Parse = parse
    TryParse = try_parse
    ToDouble = to_double
    ToStoreString = to_store_string
    ToString = to_string
    ToBoolean = to_boolean
    ToInt32 = to_int32
    ToInt64 = to_int64
    CompareTo = compare_to
    Equals = equals


FInt64.MinValue = FInt64(INT64_MIN)
FInt64.MaxValue = FInt64(INT64_MAX)
FInt64.NaN = FInt64(_NAN_VALUE)
FInt64.NegativeInfinity = FInt64(_NEG_INF_VALUE)
FInt64.PositiveInfinity = FInt64(_POS_INF_VALUE)
FInt64.Zero = FInt64(0)
FInt64.One = FInt64(_ANCHOR)
FInt64.NegativeOne = FInt64(-_ANCHOR)
FInt64.NegativeZero = FInt64(0)
FInt64.E = FInt64(double_to_int64(math.e * _ANCHORD))
FInt64.Pi = FInt64(double_to_int64(math.pi * _ANCHORD))
FInt64.AdditiveIdentity = FInt64(0)
FInt64.MultiplicativeIdentity = FInt64(_ANCHOR)

# C# alias
fint64 = FInt64
