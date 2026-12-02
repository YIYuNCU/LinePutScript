"""String splitting helper matching C# ``Sub.Split``."""

from __future__ import annotations


def split_limited(text: str, separator: str, count: int = -1) -> list[str]:
    """Split ``text`` by ``separator`` at most ``count`` times (``-1`` for unlimited)."""
    if count == -1:
        return text.split(separator)
    return text.split(separator, count)
