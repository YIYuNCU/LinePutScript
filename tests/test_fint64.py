"""Tests for FInt64 fixed-precision 64-bit decimal."""

import math
import pytest

from lineputscript import FInt64, fint64
from lineputscript.utils.numeric import INT64_MAX, INT64_MIN


def test_factories_and_conversions() -> None:
    assert FInt64 is fint64
    assert FInt64.from_int(42).to_double() == 42.0
    assert FInt64.from_int(42).to_int64() == 42
    assert FInt64.from_int(42).to_int32() == 42
    assert FInt64.from_int(42).to_store_string() == "42000000000"
    assert FInt64.from_int(42).to_string() == "42"

    pi_approx = FInt64.from_double(3.14159)
    assert pi_approx.to_double() == pytest.approx(3.14159)
    assert pi_approx.to_store_string() == "3141590000"

    raw = FInt64.from_long(1_500_000_000)
    assert raw.to_double() == 1.5
    assert str(raw) == "1.5"
    assert FInt64(1_500_000_000) == raw
    assert FInt64(1.5) == raw


def test_parse_and_try_parse() -> None:
    # Plain integer is raw m_value (store format)
    assert FInt64.parse("1000000000").to_double() == 1.0
    assert FInt64.parse("-500000000").to_double() == -0.5
    # Fractional string parses as double
    assert FInt64.parse("3.25").to_double() == 3.25
    assert FInt64.parse("invalid").is_nan()
    assert FInt64.parse(None).is_nan()

    ok, val = FInt64.try_parse("2.5")
    assert ok is True
    assert val.to_double() == 2.5

    ok2, val2 = FInt64.try_parse("bad")
    assert ok2 is False
    assert val2 == FInt64.Zero


def test_arithmetic_and_operators() -> None:
    a = FInt64.from_double(10.5)
    b = FInt64.from_double(2.5)
    assert (a + b).to_double() == 13.0
    assert (a - b).to_double() == 8.0
    assert (a * b).to_double() == 26.25
    assert (a / b).to_double() == 4.2
    assert (-a).to_double() == -10.5
    assert (a + 1.5).to_double() == 12.0
    assert (a - 0.5).to_double() == 10.0
    assert (a * 2).to_double() == 21.0
    assert (a / 2).to_double() == 5.25
    assert a.increment().to_double() == 11.5
    assert a.decrement().to_double() == 9.5


def test_negative_truncation_toward_zero() -> None:
    # Crucial difference vs Python floor division //
    neg = FInt64.from_long(-1_500_000_000)
    assert neg.to_int64() == -1
    assert neg.to_int32() == -1

    a = FInt64.from_double(-7.0)
    b = FInt64.from_double(2.0)
    assert (a / b).to_double() == -3.5
    assert (FInt64.from_double(-3.5) * FInt64.from_double(2.0)).to_double() == -7.0


def test_overflow_wrap_and_special_values() -> None:
    assert FInt64.MaxValue.add(FInt64.from_long(1)).m_value == INT64_MIN
    assert FInt64.MinValue.sub(FInt64.from_long(1)).m_value == INT64_MAX

    assert FInt64.NaN.is_nan()
    assert math.isnan(FInt64.NaN.to_double())
    assert not FInt64.NaN.equals(FInt64.NaN)
    assert FInt64.NaN != FInt64.NaN
    assert not FInt64.NaN.is_finite()
    assert FInt64.PositiveInfinity.is_positive_infinity()
    assert FInt64.NegativeInfinity.is_negative_infinity()
    assert FInt64.PositiveInfinity.is_infinity()
    assert FInt64.from_double(float("nan")).is_nan()
    assert FInt64.from_double(float("inf")).is_positive_infinity()
    assert FInt64.from_double(float("-inf")).is_negative_infinity()

    assert FInt64.Zero.is_finite()
    assert not FInt64.Zero.is_normal()
    assert FInt64.One.is_normal()
    assert not FInt64.One.to_boolean()  # m_value > Anchor (strictly greater)
    assert FInt64.from_double(1.1).to_boolean()


def test_bitwise_and_comparisons() -> None:
    a = FInt64.from_long(0b1100)
    b = FInt64.from_long(0b1010)
    assert (a & b).m_value == 0b1000
    assert (a | b).m_value == 0b1110
    assert (a ^ b).m_value == 0b0110
    assert (~FInt64.from_long(0)).m_value == -1

    assert FInt64.from_int(1) < FInt64.from_int(2)
    assert FInt64.from_int(2) > FInt64.from_int(1)
    assert FInt64.from_int(2) >= FInt64.from_int(2)
    assert FInt64.from_int(2) <= FInt64.from_int(2)
    assert FInt64.NaN.compare_to(FInt64.Zero) == -1
    assert FInt64.Zero.compare_to(FInt64.NaN) == 1
