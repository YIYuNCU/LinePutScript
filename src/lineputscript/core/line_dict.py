"""Dictionary-backed ``LineDict`` (C# ``Line_D``) with unique sub names."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any, overload

from .line_base import LineBase
from .sub import Sub


class LineDict(LineBase):
    """Like :class:`Line`, but subs are keyed by unique name (C# ``Line_D``).

    Adding a sub with an existing name replaces it; lookups by name are O(1);
    iteration preserves insertion order. Info searches match against display text.
    """

    _subs: dict[str, Sub]

    @overload
    def __init__(self) -> None: ...
    @overload
    def __init__(self, name_or_lps: str) -> None: ...
    @overload
    def __init__(self, name_or_lps: LineBase) -> None: ...
    @overload
    def __init__(self, name_or_lps: str, info: str, text_or_subs: str = "", *rest: Sub) -> None: ...
    @overload
    def __init__(self, name_or_lps: str, info: str, text_or_subs: Iterable[Sub], *rest: str) -> None: ...

    def __init__(
        self,
        name_or_lps: str | LineBase | None = None,
        info: str | None = None,
        text_or_subs: str | Iterable[Sub] | None = None,
        *rest: Any,
    ) -> None:
        super().__init__()
        self._subs = {}
        self._init_line(name_or_lps, info, text_or_subs, rest)

    @property
    def subs(self) -> list[Sub]:
        """Snapshot list of subs in insertion order (not a live view)."""
        return list(self._subs.values())

    @subs.setter
    def subs(self, value: list[Sub]) -> None:
        self._subs.clear()
        for sub in value:
            self._subs[sub.name] = sub

    @property
    def count(self) -> int:
        return len(self._subs)

    def add_sub(self, new_sub: Sub) -> None:
        self._subs[new_sub.name] = new_sub

    def add_or_replace_sub(self, new_sub: Sub) -> None:
        self._subs[new_sub.name] = new_sub

    def insert_sub(self, index: int, new_sub: Sub) -> None:
        entries = [s for s in self._subs.values() if s.name != new_sub.name]
        entries.insert(index, new_sub)
        self.subs = entries

    def remove(self, target: Sub | str) -> bool:
        name = target if isinstance(target, str) else target.name
        return self._subs.pop(name, None) is not None

    def remove_all(self, sub_name: str) -> None:
        self._subs.pop(sub_name, None)

    def remove_at(self, index: int) -> None:
        sub = self.at(index)
        if sub is not None:
            self._subs.pop(sub.name, None)

    def contains(self, target: Sub | str) -> bool:
        name = target if isinstance(target, str) else target.name
        return name in self._subs

    def clear(self) -> None:
        self._subs.clear()

    def at(self, index: int) -> Sub | None:
        subs = self.subs
        n = len(subs)
        if index < 0:
            index += n
        return subs[index] if 0 <= index < n else None

    # Dictionary lines compare display text (info_display / GetString) when matching by info.
    def find(self, sub_name: str, sub_info: str | None = None) -> Sub | None:
        sub = self._subs.get(sub_name)
        if sub is None:
            return None
        return sub if (sub_info is None or sub.info_display == sub_info) else None

    def find_info(self, sub_info: str) -> Sub | None:
        for sub in self._subs.values():
            if sub.info_display == sub_info:
                return sub
        return None

    def find_all(self, sub_name: str, sub_info: str | None = None) -> list[Sub]:
        sub = self._subs.get(sub_name) if sub_info is None else self.find(sub_name, sub_info)
        return [] if sub is None else [sub]

    def find_all_info(self, sub_info: str) -> list[Sub]:
        return [s for s in self._subs.values() if s.info_display == sub_info]

    def index_of(self, sub_name: str) -> int:
        for i, name in enumerate(self._subs.keys()):
            if name == sub_name:
                return i
        return -1

    def indexs_of(self, sub_name: str) -> list[int]:
        i = self.index_of(sub_name)
        return [] if i == -1 else [i]

    def __iter__(self) -> Iterator[Sub]:
        return iter(self._subs.values())

    def clone(self) -> LineDict:
        return LineDict(self)


# C# compatible alias
Line_D = LineDict
