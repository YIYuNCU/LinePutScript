"""Ordered list-backed ``Line`` (``name#info:|sub#info:|text///comments``)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any, overload

from .line_base import LineBase
from .sub import Sub


class Line(LineBase):
    """A line with an ordered list of :class:`Sub` entries (duplicate names allowed)."""

    _subs: list[Sub]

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
        self._subs = []
        self._init_line(name_or_lps, info, text_or_subs, rest)

    @property
    def subs(self) -> list[Sub]:
        return self._subs

    @subs.setter
    def subs(self, value: list[Sub]) -> None:
        self._subs = list(value)

    @property
    def count(self) -> int:
        return len(self._subs)

    def add_sub(self, new_sub: Sub) -> None:
        self._subs.append(new_sub)

    def add_or_replace_sub(self, new_sub: Sub) -> None:
        """Copy ``new_sub`` into the existing sub with the same name, or append it."""
        old = self.find(new_sub.name)
        if old is not None:
            old.set(new_sub)
        else:
            self._subs.append(new_sub)

    def insert_sub(self, index: int, new_sub: Sub) -> None:
        self._subs.insert(index, new_sub)

    def remove(self, target: Sub | str) -> bool:
        """Remove a sub instance (by identity) or the first sub with the given name."""
        if isinstance(target, str):
            for i, sub in enumerate(self._subs):
                if sub.name == target:
                    del self._subs[i]
                    return True
            return False
        for i, sub in enumerate(self._subs):
            if sub is target:
                del self._subs[i]
                return True
        return False

    def remove_all(self, sub_name: str) -> None:
        self._subs = [s for s in self._subs if s.name != sub_name]

    def remove_at(self, index: int) -> None:
        del self._subs[index]

    def contains(self, target: Sub | str) -> bool:
        if isinstance(target, str):
            return any(s.name == target for s in self._subs)
        return any(s is target for s in self._subs)

    def clear(self) -> None:
        self._subs = []

    def at(self, index: int) -> Sub | None:
        n = len(self._subs)
        if index < 0:
            index += n
        return self._subs[index] if 0 <= index < n else None

    def find(self, sub_name: str, sub_info: str | None = None) -> Sub | None:
        for sub in self._subs:
            if sub.name == sub_name and (sub_info is None or sub.info == sub_info):
                return sub
        return None

    def find_info(self, sub_info: str) -> Sub | None:
        for sub in self._subs:
            if sub.info == sub_info:
                return sub
        return None

    def find_all(self, sub_name: str, sub_info: str | None = None) -> list[Sub]:
        return [
            s
            for s in self._subs
            if s.name == sub_name and (sub_info is None or s.info == sub_info)
        ]

    def find_all_info(self, sub_info: str) -> list[Sub]:
        return [s for s in self._subs if s.info == sub_info]

    def index_of(self, sub_name: str) -> int:
        for i, sub in enumerate(self._subs):
            if sub.name == sub_name:
                return i
        return -1

    def indexs_of(self, sub_name: str) -> list[int]:
        return [i for i, sub in enumerate(self._subs) if sub.name == sub_name]

    def __iter__(self) -> Iterator[Sub]:
        return iter(self._subs)

    def clone(self) -> Line:
        return Line(self)
