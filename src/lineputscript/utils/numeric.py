"""Helpers reproducing .NET numeric and DateTime conversion semantics."""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone

INT64_MAX = 9223372036854775807
INT64_MIN = -9223372036854775808
INT32_MAX = 2147483647
INT32_MIN = -2147483648
_TWO_POW_63 = 9223372036854775808.0
_MASK_64 = (1 << 64) - 1
_SIGN_64 = 1 << 63
_MASK_32 = (1 << 32) - 1
_SIGN_32 = 1 << 31


def wrap_int64(value: int) -> int:
    """Wrap an integer to signed 64-bit range (C# unchecked ``long``)."""
    return ((value + _SIGN_64) & _MASK_64) - _SIGN_64


def wrap_int32(value: int) -> int:
    """Wrap an integer to signed 32-bit range (C# unchecked ``(int)``)."""
    return ((value + _SIGN_32) & _MASK_32) - _SIGN_32


def trunc_div(a: int, b: int) -> int:
    """Integer division truncating toward zero (C# ``a / b``)."""
    q = abs(a) // abs(b)
    return -q if (a < 0) ^ (b < 0) else q


def double_to_int64(value: float) -> int:
    """C# ``(long)doubleValue``: truncates toward zero, saturates, NaN -> 0."""
    if math.isnan(value):
        return 0
    if value >= _TWO_POW_63:
        return INT64_MAX
    if value <= -_TWO_POW_63:
        return INT64_MIN
    return int(math.trunc(value))


def double_to_int32(value: float) -> int:
    """C# ``(int)doubleValue``: truncates toward zero, saturates, NaN -> 0."""
    if math.isnan(value):
        return 0
    if value >= INT32_MAX:
        return INT32_MAX
    if value <= INT32_MIN:
        return INT32_MIN
    return int(math.trunc(value))


_INT_RE = re.compile(r"^[+-]?\d+$")
_DOUBLE_RE = re.compile(r"^[+-]?(?:\d+(?:,\d+)*(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
_SPECIAL_RE = re.compile(r"^([+-]?)(?:(infinity)|(nan))$", re.IGNORECASE)


def try_parse_int64(text: str) -> int | None:
    """C# ``long.TryParse(string)``."""
    t = text.strip()
    if not _INT_RE.match(t):
        return None
    v = int(t)
    return v if INT64_MIN <= v <= INT64_MAX else None


def try_parse_int32(text: str) -> int | None:
    """C# ``int.TryParse(string)``."""
    t = text.strip()
    if not _INT_RE.match(t):
        return None
    v = int(t)
    return v if INT32_MIN <= v <= INT32_MAX else None


def try_parse_double(text: str) -> float | None:
    """C# ``double.TryParse(string)`` with NumberStyles.Float | AllowThousands."""
    t = text.strip()
    if not t:
        return None
    if _DOUBLE_RE.match(t):
        return float(t.replace(",", "") if "," in t else t)
    m = _SPECIAL_RE.match(t)
    if m is None:
        return None
    if m.group(3) is not None:
        return float("nan")
    return float("-inf") if m.group(1) == "-" else float("inf")


def format_double(value: float) -> str:
    """Format a float like .NET Core 3.0+ ``double.ToString()`` (invariant culture).

    Uses shortest round-trip representation; switches to scientific notation
    (``E+XX`` / ``E-XX``) when the base-10 exponent is >= 15 or <= -5.
    """
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "-Infinity" if value < 0 else "Infinity"
    if value == 0.0:
        return "-0" if math.copysign(1.0, value) < 0 else "0"

    sign = "-" if value < 0 else ""
    abs_val = -value if value < 0 else value
    raw = repr(abs_val)

    # Extract shortest significant digits and base-10 exponent from repr(abs_val).
    if "e" in raw or "E" in raw:
        mant, exp_s = raw.lower().split("e")
        exp = int(exp_s)
        if "." in mant:
            int_part, frac_part = mant.split(".")
            digits = int_part + frac_part
            exp += len(int_part) - 1
        else:
            digits = mant
            exp += len(mant) - 1
        digits = digits.rstrip("0")
    else:
        if "." in raw:
            int_part, frac_part = raw.split(".")
            if int_part == "0":
                stripped = frac_part.lstrip("0")
                leading_zeros = len(frac_part) - len(stripped)
                digits = stripped.rstrip("0")
                exp = -(leading_zeros + 1)
            else:
                digits = (int_part + frac_part).rstrip("0")
                exp = len(int_part) - 1
        else:
            digits = raw.rstrip("0")
            exp = len(raw) - 1

    if exp >= 15 or exp < -4:
        mantissa = digits[0] if len(digits) == 1 else f"{digits[0]}.{digits[1:]}"
        abs_exp = abs(exp)
        exp_sign = "-" if exp < 0 else "+"
        exp_str = f"{abs_exp:02d}"
        return f"{sign}{mantissa}E{exp_sign}{exp_str}"

    if exp >= 0:
        if len(digits) <= exp + 1:
            return sign + digits + ("0" * (exp + 1 - len(digits)))
        return sign + digits[: exp + 1] + "." + digits[exp + 1 :]

    return sign + "0." + ("0" * (-exp - 1)) + digits


# ---------------------------------------------------------------------------
# DateTime <-> .NET ticks (100ns intervals since 0001-01-01 00:00:00).
# ---------------------------------------------------------------------------

EPOCH_TICKS = 621355968000000000  # ticks at 1970-01-01 00:00:00
MAX_TICKS = 3155378975999999999  # DateTime.MaxValue (9999-12-31 23:59:59.9999999)
TICKS_PER_US = 10
TICKS_PER_MS = 10_000
TICKS_PER_SECOND = 10_000_000

MIN_DATETIME = datetime(1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
MAX_DATETIME = datetime(9999, 12, 31, 23, 59, 59, 999999, tzinfo=timezone.utc)


def min_date() -> datetime:
    """Return ``DateTime.MinValue`` (0001-01-01 00:00:00 UTC)."""
    return MIN_DATETIME


def max_date() -> datetime:
    """Return ``DateTime.MaxValue`` (9999-12-31 23:59:59.999999 UTC)."""
    return MAX_DATETIME


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def date_to_ticks(dt: datetime) -> int:
    """Convert a Python ``datetime`` to .NET 100ns ticks."""
    u = _normalize_utc(dt)
    if u <= MIN_DATETIME:
        return 0
    if u >= MAX_DATETIME:
        return MAX_TICKS
    delta = u - MIN_DATETIME
    return (delta.days * 86400 + delta.seconds) * TICKS_PER_SECOND + delta.microseconds * TICKS_PER_US


def ticks_to_date(ticks: int) -> datetime:
    """Convert .NET 100ns ticks to a UTC ``datetime``."""
    if ticks <= 0:
        return MIN_DATETIME
    if ticks >= MAX_TICKS:
        return MAX_DATETIME
    return MIN_DATETIME + timedelta(microseconds=ticks // TICKS_PER_US)


def format_date_time(dt: datetime) -> str:
    """Format a datetime like C# ``DateTime.ToString("yyyy-MM-dd HH:mm:ss")``."""
    u = _normalize_utc(dt)
    return (
        f"{u.year:04d}-{u.month:02d}-{u.day:02d} "
        f"{u.hour:02d}:{u.minute:02d}:{u.second:02d}"
    )


_DATE_RE = re.compile(
    r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})"
    r"(?:[ T](\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d{1,7}))?)?)?"
    r"\s*(Z|[+-]\d{2}(?::?\d{2})?)?$"
)


def try_parse_date_strict(text: str) -> datetime | None:
    """Parse ``yyyy-MM-dd[ HH:mm[:ss[.fffffff]]][Z|+HH:MM]`` (also with ``/`` or ``T``)."""
    m = _DATE_RE.match(text.strip())
    if m is None:
        return None
    year = int(m.group(1))
    month = int(m.group(2))
    day = int(m.group(3))
    hour = int(m.group(4)) if m.group(4) is not None else 0
    minute = int(m.group(5)) if m.group(5) is not None else 0
    second = int(m.group(6)) if m.group(6) is not None else 0
    frac = m.group(7)
    microsecond = int(frac.ljust(6, "0")[:6]) if frac is not None else 0

    try:
        dt = datetime(year, month, day, hour, minute, second, microsecond, tzinfo=timezone.utc)
    except ValueError:
        return None

    zone = m.group(8)
    if zone is not None and zone != "Z":
        sign = -1 if zone[0] == "-" else 1
        digits = zone[1:].replace(":", "")
        offset_mins = int(digits[:2]) * 60 + (int(digits[2:]) if len(digits) > 2 else 0)
        try:
            dt = dt - timedelta(minutes=sign * offset_mins)
        except OverflowError:
            return None

    return dt
