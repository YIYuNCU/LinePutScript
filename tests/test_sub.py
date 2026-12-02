"""Tests for Sub core class and C# compatibility."""

from datetime import datetime, timezone

from lineputscript import FInt64, SetObject, Sub


def test_sub_constructors_and_parsing() -> None:
    s0 = Sub()
    assert s0.name == ""
    assert s0.info == ""
    assert str(s0) == ":|"

    s1 = Sub("key#hello/nworld")
    assert s1.name == "key"
    assert s1.info == "hello/nworld"
    assert s1.info_display == "hello\nworld"
    assert str(s1) == "key#hello/nworld:|"

    s2 = Sub("key", "a|b#c")
    assert s2.info == "a/!|b/idc"
    assert s2.info_display == "a|b#c"

    s3 = Sub("tags", "alpha", "beta,2", "gamma")
    assert s3.get_infos() == ["alpha", "beta,2", "gamma"]
    assert s3.first() == "alpha"
    assert s3.last() == "gamma"
    assert list(s3) == ["alpha", "beta,2", "gamma"]

    s4 = Sub("obj", SetObject.from_int(7))
    assert s4.get_integer() == 7
    assert s4.info == "7"

    s5 = Sub(s4)
    assert s5 == s4
    s5.set_integer(8)
    assert s4.get_integer() == 7


def test_sub_typed_values_and_csharp_aliases() -> None:
    sub = Sub("score", "")
    sub.InfoToInt = 42
    assert sub.GetInteger() == 42
    assert sub.InfoToInt64 == 42
    assert sub.InfoToDouble == 42.0
    assert sub.InfoToBoolean is True
    assert sub.info == "42"

    sub.SetDouble(12.5)
    assert sub.GetDouble() == 12.5
    assert sub.GetInteger() == 12

    sub.SetFloat(FInt64.from_double(3.5))
    assert sub.GetFloat().to_double() == 3.5
    assert sub.info == "3500000000"
    assert sub.Info == "3.5"

    dt = datetime(2024, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    sub.SetDateTime(dt)
    assert sub.info == "638397614450000000"
    assert sub.Info == "2024-01-02 03:04:05"
    assert sub.GetDateTime() == dt

    sub.SetBoolean(False)
    assert sub.info == "False"
    assert sub.GetBoolean() is False


def test_sub_id_compare_clone() -> None:
    num_sub = Sub("12345", "val")
    assert num_sub.id == 12345
    assert num_sub.ID == 12345
    num_sub.ID = 67890
    assert num_sub.Name == "67890"

    txt_sub = Sub("abc", "1")
    assert txt_sub.id == Sub.GetHashCode("abc")

    clone = txt_sub.Clone()
    assert clone == txt_sub
    assert clone.CompareTo(txt_sub) == 0
    assert Sub("a", "1").CompareTo(Sub("b", "1")) == -1
