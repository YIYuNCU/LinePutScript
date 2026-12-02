"""Ordered LPS document (``LPS``) and line-splitting helpers."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any, TypeVar, overload

from ..structure.gobj import gbol, gdat, gdbe, gflt, gi64, gint, gobj, gstr
from ..utils.fint64 import FInt64
from ..utils.numeric import min_date, wrap_int32, wrap_int64
from .line import Line
from .line_base import LineBase
from .sub import Sub

_SelfT = TypeVar("_SelfT", bound="LPS")


def for_each_lps_line(text: str, on_line: Callable[[str], None]) -> None:
    """Split LPS file text into non-empty lines and pass each to ``on_line``.

    Mirrors C# ``LPS.Load``: strips UTF-8 BOM and ``\\r``, joins continuation
    markers (``:\\n|`` -> ``/n`` and ``:\\n:`` -> ``""``), and skips only empty lines.
    """
    s = text
    if s.startswith("\ufeff"):
        s = s[1:]
    if "\r" in s:
        s = s.replace("\r", "")
    if ":\n" in s:
        s = s.replace(":\n|", "/n").replace(":\n:", "")
    for line in s.split("\n"):
        if line:
            on_line(line)


def lps_string(line: LineBase) -> str:
    """Serialize any line with ``:|`` always emitted."""
    if isinstance(line, LineBase):
        return line.to_lps_string()
    parts: list[str] = []
    line.to_string(parts)
    return parts[1]


class LPS:
    """An ordered LinePutScript document (list of :class:`LineBase` entries)."""

    assemblage: list[LineBase]

    @overload
    def __init__(self) -> None: ...
    @overload
    def __init__(self, lps_or_line: str) -> None: ...
    @overload
    def __init__(self, lps_or_line: Iterable[LineBase]) -> None: ...
    @overload
    def __init__(self, lps_or_line: LineBase, *more_lines: LineBase) -> None: ...

    def __init__(
        self,
        lps_or_line: str | LineBase | Iterable[LineBase] | None = None,
        *more_lines: LineBase,
    ) -> None:
        self.assemblage = []
        if lps_or_line is None:
            return
        if isinstance(lps_or_line, str):
            self.load(lps_or_line)
        elif isinstance(lps_or_line, LineBase):
            self.add_line(lps_or_line)
            if more_lines:
                self.add_range(more_lines)
        else:
            self.add_range(lps_or_line)

    @classmethod
    def from_file(cls: type[_SelfT], path: str | Path, encoding: str = "utf-8") -> _SelfT:
        """Read and parse an LPS file from disk."""
        content = Path(path).read_text(encoding=encoding)
        return cls(content)

    def to_file(self, path: str | Path, encoding: str = "utf-8") -> None:
        """Write this LPS document to disk."""
        Path(path).write_text(self.to_string(), encoding=encoding)

    def load(self, lps_or_lines: str | Iterable[LineBase]) -> None:
        if isinstance(lps_or_lines, str):
            lines: list[LineBase] = []
            for_each_lps_line(lps_or_lines, lambda s: lines.append(Line(s)))
            self.assemblage = lines
        else:
            self.assemblage = []
            self.add_range(lps_or_lines)

    def clear(self) -> None:
        self.assemblage = []

    def add_line(self, new_line: LineBase) -> None:
        self.assemblage.append(new_line)

    def add_or_replace_line(self, new_line: LineBase) -> None:
        old = self.find_line(new_line.name)
        if old is not None:
            old.load(new_line)
        else:
            self.assemblage.append(new_line)

    def add_range(self, new_lines: Iterable[LineBase]) -> None:
        self.assemblage.extend(new_lines)

    def insert_line(self, index: int, new_line: LineBase) -> None:
        self.assemblage.insert(index, new_line)

    def insert_range(self, index: int, new_lines: Iterable[LineBase]) -> None:
        lines = list(new_lines)
        self.assemblage[index:index] = lines

    def remove(self, target: LineBase | str) -> bool:
        if isinstance(target, str):
            for i, line in enumerate(self.assemblage):
                if line.name == target:
                    del self.assemblage[i]
                    return True
            return False
        for i, line in enumerate(self.assemblage):
            if line is target:
                del self.assemblage[i]
                return True
        return False

    def remove_all(self, target: LineBase | str) -> None:
        if isinstance(target, str):
            self.assemblage = [line for line in self.assemblage if line.name != target]
        else:
            self.assemblage = [line for line in self.assemblage if line is not target]

    def remove_at(self, index: int) -> None:
        del self.assemblage[index]

    def contains(self, target: LineBase | Sub) -> bool:
        if isinstance(target, LineBase):
            return any(line is target for line in self.assemblage)
        return any(line.contains(target) for line in self.assemblage)

    def contains_line(self, value: str) -> bool:
        return self.find_line(value) is not None

    def contains_sub(self, value: str) -> bool:
        return any(line.contains(value) for line in self.assemblage)

    # ---- line lookup --------------------------------------------------------

    def find_line(self, line_name: str, line_info: str | None = None) -> LineBase | None:
        for line in self.assemblage:
            if line.name == line_name and (line_info is None or line.info == line_info):
                return line
        return None

    def find_line_info(self, line_info: str) -> LineBase | None:
        for line in self.assemblage:
            if line.info == line_info:
                return line
        return None

    def find_or_add_line(self, line_name: str) -> LineBase:
        existing = self.find_line(line_name)
        if existing is not None:
            return existing
        line = Line()
        line.name = line_name
        self.assemblage.append(line)
        return line

    def get(self, line_name: str) -> LineBase:
        """Find the line or add an empty one (C# indexer getter)."""
        return self.find_or_add_line(line_name)

    def find_all_line(self, line_name: str, line_info: str | None = None) -> list[LineBase]:
        return [
            line
            for line in self.assemblage
            if line.name == line_name and (line_info is None or line.info == line_info)
        ]

    def find_all_line_info(self, line_info: str) -> list[LineBase]:
        return [line for line in self.assemblage if line.info == line_info]

    # ---- cross-line sub lookup ----------------------------------------------

    def find_sub(self, sub_name: str, sub_info: str | None = None) -> Sub | None:
        for line in self.assemblage:
            found = line.find(sub_name, sub_info)
            if found is not None:
                return found
        return None

    def find_sub_info(self, sub_info: str) -> Sub | None:
        for line in self.assemblage:
            found = line.find_info(sub_info)
            if found is not None:
                return found
        return None

    def find_all_sub(self, sub_name: str, sub_info: str | None = None) -> list[Sub]:
        results: list[Sub] = []
        for line in self.assemblage:
            results.extend(line.find_all(sub_name, sub_info))
        return results

    def find_all_sub_info(self, sub_info: str) -> list[Sub]:
        results: list[Sub] = []
        for line in self.assemblage:
            results.extend(line.find_all_info(sub_info))
        return results

    # ---- substring search ---------------------------------------------------

    def search_all_line(self, value: str) -> list[LineBase]:
        return [line for line in self.assemblage if value in line.name]

    def search_line(self, value: str) -> LineBase | None:
        for line in self.assemblage:
            if value in line.name:
                return line
        return None

    def search_all_sub(self, value: str) -> list[Sub]:
        results: list[Sub] = []
        for line in self.assemblage:
            results.extend(line.search_all(value))
        return results

    def search_sub(self, value: str) -> Sub | None:
        for line in self.assemblage:
            found = line.search(value)
            if found is not None:
                return found
        return None

    # ---- indices & sequence helpers -----------------------------------------

    def index_of(self, line_name: str) -> int:
        for i, line in enumerate(self.assemblage):
            if line.name == line_name:
                return i
        return -1

    def indexs_of(self, line_name: str) -> list[int]:
        return [i for i, line in enumerate(self.assemblage) if line.name == line_name]

    def first(self) -> LineBase | None:
        return self.assemblage[0] if self.assemblage else None

    def last(self) -> LineBase | None:
        return self.assemblage[-1] if self.assemblage else None

    def to_list(self) -> list[LineBase]:
        return list(self.assemblage)

    # ---- hashing ------------------------------------------------------------

    def get_long_hash_code(self) -> int:
        h = 0
        for line in self.assemblage:
            h += line.get_long_hash_code()
        return wrap_int64(h)

    def get_hash_code(self) -> int:
        return wrap_int32(self.get_long_hash_code())

    # ---- typed line shorthands ----------------------------------------------

    def get_line_bool(self, line_name: str) -> bool:
        line = self.find_line(line_name)
        return line.get_boolean() if line is not None else False

    def set_line_bool(self, line_name: str, value: bool) -> None:
        self.find_or_add_line(line_name).set_boolean(value)

    def get_line_int(self, line_name: str, default_value: int = 0) -> int:
        line = self.find_line(line_name)
        return line.get_integer() if line is not None else default_value

    def set_line_int(self, line_name: str, value: int) -> None:
        self.find_or_add_line(line_name).set_integer(value)

    def get_line_int64(self, line_name: str, default_value: int = 0) -> int:
        line = self.find_line(line_name)
        return line.get_integer64() if line is not None else default_value

    def set_line_int64(self, line_name: str, value: int) -> None:
        self.find_or_add_line(line_name).set_integer64(value)

    def get_line_string(self, line_name: str, default_value: str | None = None) -> str | None:
        line = self.find_line(line_name)
        return line.info_display if line is not None else default_value

    def set_line_string(self, line_name: str, value: str | None) -> None:
        self.find_or_add_line(line_name).info_display = "" if value is None else value

    def get_line_double(self, line_name: str, default_value: float = 0.0) -> float:
        line = self.find_line(line_name)
        return line.get_double() if line is not None else default_value

    def set_line_double(self, line_name: str, value: float) -> None:
        self.find_or_add_line(line_name).set_double(value)

    def get_line_float(self, line_name: str, default_value: FInt64 | None = None) -> FInt64:
        line = self.find_line(line_name)
        if line is not None:
            return line.get_float()
        return FInt64.Zero if default_value is None else default_value

    def set_line_float(self, line_name: str, value: FInt64) -> None:
        self.find_or_add_line(line_name).set_float(value)

    def get_line_date_time(self, line_name: str, default_value: datetime | None = None) -> datetime:
        line = self.find_line(line_name)
        if line is not None:
            return line.get_date_time()
        return min_date() if default_value is None else default_value

    def set_line_date_time(self, line_name: str, value: datetime) -> None:
        self.find_or_add_line(line_name).set_date_time(value)

    # ---- size & serialization -----------------------------------------------

    @property
    def length(self) -> int:
        """Approximate size of the serialized text (C# ``LPS.Length``)."""
        total = 3
        for line in self.assemblage:
            total += len(line.name) + len(line.get_store_string()) + len(line.text_display) + 6
            for sub in line.subs:
                total += len(sub.name) + len(sub.get_store_string()) + 3
        return total

    @property
    def count(self) -> int:
        return len(self.assemblage)

    def to_string(self) -> str:
        return "\n".join(lps_string(line) for line in self.assemblage)

    # ---- Python container & gobj indexer protocol ---------------------------

    @overload
    def __getitem__(self, key: str) -> LineBase: ...
    @overload
    def __getitem__(self, key: int) -> LineBase: ...
    @overload
    def __getitem__(self, key: gstr) -> str | None: ...
    @overload
    def __getitem__(self, key: gbol) -> bool: ...
    @overload
    def __getitem__(self, key: gint) -> int: ...
    @overload
    def __getitem__(self, key: gi64) -> int: ...
    @overload
    def __getitem__(self, key: gdbe) -> float: ...
    @overload
    def __getitem__(self, key: gdat) -> datetime: ...
    @overload
    def __getitem__(self, key: gflt) -> FInt64: ...

    def __getitem__(self, key: str | int | gobj) -> Any:
        if isinstance(key, str):
            return self.find_or_add_line(key)
        if isinstance(key, int) and not isinstance(key, bool):
            return self.assemblage[key]
        if isinstance(key, gstr):
            return self.get_line_string(key.value)
        if isinstance(key, gbol):
            return self.get_line_bool(key.value)
        if isinstance(key, gint):
            return self.get_line_int(key.value)
        if isinstance(key, gi64):
            return self.get_line_int64(key.value)
        if isinstance(key, gdbe):
            return self.get_line_double(key.value)
        if isinstance(key, gdat):
            return self.get_line_date_time(key.value)
        if isinstance(key, gflt):
            return self.get_line_float(key.value)
        raise TypeError(f"Unsupported key type: {type(key).__name__}")

    def __setitem__(self, key: str | gobj, value: Any) -> None:
        if isinstance(key, str):
            if isinstance(value, LineBase):
                self.add_or_replace_line(value)
            else:
                self.find_or_add_line(key).info_display = "" if value is None else str(value)
        elif isinstance(key, gstr):
            self.set_line_string(key.value, value)
        elif isinstance(key, gbol):
            self.set_line_bool(key.value, value)
        elif isinstance(key, gint):
            self.set_line_int(key.value, value)
        elif isinstance(key, gi64):
            self.set_line_int64(key.value, value)
        elif isinstance(key, gdbe):
            self.set_line_double(key.value, value)
        elif isinstance(key, gdat):
            self.set_line_date_time(key.value, value)
        elif isinstance(key, gflt):
            self.set_line_float(key.value, value)
        else:
            raise TypeError(f"Unsupported key type: {type(key).__name__}")

    def __delitem__(self, key: str | int) -> None:
        if isinstance(key, int) and not isinstance(key, bool):
            self.remove_at(key)
        elif isinstance(key, str):
            if not self.remove(key):
                raise KeyError(key)
        else:
            raise TypeError(f"Unsupported key type: {type(key).__name__}")

    def __contains__(self, target: object) -> bool:
        if isinstance(target, gobj):
            return self.contains_line(target.value)
        if isinstance(target, str):
            return self.contains_line(target)
        if isinstance(target, (LineBase, Sub)):
            return self.contains(target)
        return False

    def __len__(self) -> int:
        return self.count

    def __iter__(self) -> Iterator[LineBase]:
        return iter(self.assemblage)

    def __str__(self) -> str:
        return self.to_string()

    def __repr__(self) -> str:
        return f"{type(self).__name__}(lines={self.count})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, LPS):
            return self.get_long_hash_code() == other.get_long_hash_code()
        return NotImplemented

    # ---- C# compatible aliases ----------------------------------------------

    @property
    def Assemblage(self) -> list[LineBase]:
        return self.assemblage

    @Assemblage.setter
    def Assemblage(self, value: list[LineBase]) -> None:
        self.assemblage = value

    @property
    def Length(self) -> int:
        return self.length

    @property
    def Count(self) -> int:
        return self.count

    Load = load
    Clear = clear
    Add = add_line
    AddLine = add_line
    AddorReplaceLine = add_or_replace_line
    AddRange = add_range
    InsertLine = insert_line
    InsertRange = insert_range
    Remove = remove
    RemoveAll = remove_all
    RemoveAt = remove_at
    Contains = contains
    ContainsLine = contains_line
    ContainsSub = contains_sub
    FindLine = find_line
    FindLineInfo = find_line_info
    FindorAddLine = find_or_add_line
    FindAllLine = find_all_line
    FindAllLineInfo = find_all_line_info
    FindSub = find_sub
    FindSubInfo = find_sub_info
    FindAllSub = find_all_sub
    FindAllSubInfo = find_all_sub_info
    SearchAllLine = search_all_line
    SearchLine = search_line
    SearchAllSub = search_all_sub
    SearchSub = search_sub
    IndexOf = index_of
    IndexsOf = indexs_of
    First = first
    Last = last
    ToList = to_list
    ToArray = to_list
    GetLongHashCode = get_long_hash_code
    GetHashCode = get_hash_code
    ToString = to_string
    GetBool = get_line_bool
    SetBool = set_line_bool
    GetInt = get_line_int
    SetInt = set_line_int
    GetInt64 = get_line_int64
    SetInt64 = set_line_int64
    GetString = get_line_string
    SetString = set_line_string
    GetDouble = get_line_double
    SetDouble = set_line_double
    GetFloat = get_line_float
    SetFloat = set_line_float
    GetDateTime = get_line_date_time
    SetDateTime = set_line_date_time
