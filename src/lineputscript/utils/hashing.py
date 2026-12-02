"""SHA-512 based 64-bit / 32-bit hashing matching C# ``Sub.GetHashCode(string)``."""

from __future__ import annotations

import hashlib
import struct


def get_hash_code(text: str) -> int:
    """Return the 64-bit signed hash of ``text`` (C# ``Sub.GetHashCode(string)``).

    Computed as the first 8 bytes of the UTF-8 SHA-512 digest interpreted as a
    little-endian signed 64-bit integer.
    """
    digest = hashlib.sha512(text.encode("utf-8", errors="replace")).digest()
    return struct.unpack_from("<q", digest, 0)[0]


def get_hash_code32(text: str) -> int:
    """Return the low 32 bits of the 64-bit hash as a signed 32-bit integer."""
    digest = hashlib.sha512(text.encode("utf-8", errors="replace")).digest()
    return struct.unpack_from("<i", digest, 0)[0]


# C# compatible aliases
GetHashCode = get_hash_code
GetHashCode32 = get_hash_code32
