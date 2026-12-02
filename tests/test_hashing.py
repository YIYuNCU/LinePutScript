"""Tests for SHA-512 64-bit/32-bit hashing and C# Sub.GetHashCode compatibility."""

import hashlib
import struct

import pytest

from lineputscript import LPS, Line, Sub, get_hash_code, get_hash_code32
from lineputscript.utils.numeric import INT32_MAX, INT32_MIN, INT64_MAX, INT64_MIN, wrap_int32


def _expected_hash(text: str) -> int:
    digest = hashlib.sha512(text.encode("utf-8", errors="replace")).digest()
    return struct.unpack_from("<q", digest, 0)[0]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "text",
        "LinePutScript",
        "中文",
        "emoji 😄",
        "\ud800 lone",
        "lone \udc00",
        "a" * 111,
        "a" * 112,
        "a" * 127,
        "a" * 128,
        "a" * 129,
    ],
)
def test_hash_matches_sha512_le64(text: str) -> None:
    expected = _expected_hash(text)
    assert get_hash_code(text) == expected
    assert Sub.GetHashCode(text) == expected
    assert get_hash_code32(text) == wrap_int32(expected)


def test_sub_line_lps_hash_bounds_and_hybrid_descriptor() -> None:
    sub = Sub("key", "value")
    h64 = sub.get_long_hash_code()
    h32 = sub.get_hash_code()
    assert INT64_MIN <= h64 <= INT64_MAX
    assert INT32_MIN <= h32 <= INT32_MAX
    assert sub.GetHashCode() == h32
    assert Sub.GetHashCode("key") == get_hash_code("key")

    line = Line("name#info:|a#1:|b#2:|tail")
    assert INT64_MIN <= line.get_long_hash_code() <= INT64_MAX
    assert line.GetHashCode() == wrap_int32(line.GetLongHashCode())

    doc = LPS("a#1:|\nb#2:|")
    assert INT64_MIN <= doc.get_long_hash_code() <= INT64_MAX
    assert doc.GetHashCode() == wrap_int32(doc.GetLongHashCode())
