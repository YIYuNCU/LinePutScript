"""Typed indexer key wrappers matching C# ``gobj`` (``gstr``, ``gint``, etc.).

Example::

    line[gint("count")] = 42
    n = line[gint("count")]          # -> 42
    doc[gbol("debug")] = True
    flag = doc[gbol("debug")]        # -> True
"""

from __future__ import annotations


class gobj:
    """Base typed indexer key wrapper (C# ``LinePutScript.gobj``)."""

    __slots__ = ("value",)

    def __init__(self, value: str) -> None:
        self.value = value

    @property
    def VALUE(self) -> str:
        """C# compatible property alias for ``value``."""
        return self.value

    @VALUE.setter
    def VALUE(self, val: str) -> None:
        self.value = val

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.value!r})"

    def __eq__(self, other: object) -> bool:
        if type(self) is type(other):
            return self.value == other.value  # type: ignore[attr-defined]
        return False

    def __hash__(self) -> int:
        return hash((type(self), self.value))


class gstr(gobj):
    """Typed indexer key for ``str`` values (C# ``(gstr)"key"``)."""


class gbol(gobj):
    """Typed indexer key for ``bool`` values (C# ``(gbol)"key"``)."""


class gint(gobj):
    """Typed indexer key for 32-bit ``int`` values (C# ``(gint)"key"``)."""


class gi64(gobj):
    """Typed indexer key for 64-bit ``int`` values (C# ``(gi64)"key"``)."""


class gdbe(gobj):
    """Typed indexer key for ``float`` (double) values (C# ``(gdbe)"key"``)."""


class gdat(gobj):
    """Typed indexer key for ``datetime`` values (C# ``(gdat)"key"``)."""


class gflt(gobj):
    """Typed indexer key for ``FInt64`` values (C# ``(gflt)"key"``)."""
