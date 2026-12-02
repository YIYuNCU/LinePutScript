"""Dictionary-backed LPS document (``LpsDict``, C# ``LPS_D``)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any, overload

from ..structure.gobj import gbol, gdat, gdbe, gflt, gi64, gint, gobj, gstr
from ..utils.fint64 import FInt64
from ..utils.numeric import min_date, wrap_int32, wrap_int64
from .line_base import LineBase
from .line_dict import LineDict
from .lps import for_each_lps_line, lps_string
from .sub import Sub


class LpsDict:
    """LPS document keyed by unique line name (C# ``LPS_D``).

    Adding a line with an existing name replaces it; lookups by name are O(1);
    iteration keeps insertion order. Info matching uses display text.
    """

    _lines: dict[str, LineBase]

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
        self._lines = {}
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
    def from_file(cls, path: str | Path, encoding: str = "utf-8") -> LpsDict:
        content = Path(path).read_text(encoding=encoding)
        return cls(content)

    def to_file(self, path: str | Path, encoding: str = "utf-8") -> None:
        Path(path).write_text(self.to_string(), encoding=encoding)

    @property
    def assemblage(self) -> list[LineBase]:
        """Snapshot list of lines in insertion order (not a live view)."""
        return list(self._lines.values())

    @assemblage.setter
    def assemblage(self, value: Iterable[LineBase]) -> None:
        self._lines.clear()
        for line in value:
            self._lines[line.name] = line

    def load(self, lps_or_lines: str | Iterable[LineBase]) -> None:
        self._lines.clear()
        if isinstance(lps_or_lines, str):
            def _on_line(s: str) -> None:
                line = LineDict(s)
                self._lines[line.name] = line

            for_each_lps_line(lps_or_lines, _on_line)
        else:
            self.add_range(lps_or_lines)

    def clear(self) -> None:
        self._lines.clear()

    def add_line(self, new_line: LineBase) -> None:
        self._lines[new_line.name] = new_line

    def add_or_replace_line(self, new_line: LineBase) -> None:
        self._lines[new_line.name] = new_line

    def add_range(self, new_lines: Iterable[LineBase]) -> None:
        for line in new_lines:
            self._lines[line.name] = line

    def insert_line(self, index: int, new_line: LineBase) -> None:
        lines = [x for x in self._lines.values() if x.name != new_line.name]
        lines.insert(index, new_line)
        self.assemblage = lines

    def insert_range(self, index: int, new_lines: Iterable[LineBase]) -> None:
        new_list = list(new_lines)
        names = {x.name for x in new_list}
        lines = [x for x in self._lines.values() if x.name not in names]
        lines[index:index] = new_list
        self.assemblage = lines

    def remove(self, target: LineBase | str) -> bool:
        name = target if isinstance(target, str) else target.name
        return self._lines.pop(name, None) is not None

    def remove_all(self, target: LineBase | str) -> None:
        self.remove(target)

    def remove_at(self, index: int) -> None:
        lines = self.assemblage
        if -len(lines) <= index < len(lines):
            self._lines.pop(lines[index].name, None)

    def contains(self, target: LineBase | Sub) -> bool:
        if isinstance(target, LineBase):
            return target.name in self._lines
        return any(line.contains(target) for line in self._lines.values())

    def contains_line(self, value: str) -> bool:
        return value in self._lines

    def contains_sub(self, value: str) -> bool:
        return any(line.contains(value) for line in self._lines.values())

    # Dictionary documents compare display text (info_display / GetString) when matching by info.
    def find_line(self, line_name: str, line_info: str | None = None) -> LineBase | None:
        line = self._lines.get(line_name)
        if line is None:
            return None
        return line if (line_info is None or line.info_display == line_info) else None

    def find_line_info(self, line_info: str) -> LineBase | None:
        for line in self._lines.values():
            if line.info_display == line_info:
                return line
        return None

    def find_or_add_line(self, line_name: str) -> LineBase:
        line = self._lines.get(line_name)
        if line is None:
            line = LineDict()
            line.name = line_name
            self._lines[line_name] = line
        return line

    def get(self, line_name: str) -> LineBase:
        return self.find_or_add_line(line_name)

    def find_all_line(self, line_name: str, line_info: str | None = None) -> list[LineBase]:
        line = self.find_line(line_name, line_info)
        return [] if line is None else [line]

    def find_all_line_info(self, line_info: str) -> list[LineBase]:
        return [line for line in self._lines.values() if line.info_display == line_info]

    def find_sub(self, sub_name: str, sub_info: str | None = None) -> Sub | None:
        for line in self._lines.values():
            found = line.find(sub_name, sub_info)
            if found is not None:
                return found
        return None

    def find_sub_info(self, sub_info: str) -> Sub | None:
        for line in self._lines.values():
            found = line.find_info(sub_info)
            if found is not None:
                return found
        return None

    def find_all_sub(self, sub_name: str, sub_info: str | None = None) -> list[Sub]:
        results: list[Sub] = []
        for line in self._lines.values():
            results.extend(line.find_all(sub_name, sub_info))
        return results

    def find_all_sub_info(self, sub_info: str) -> list[Sub]:
        results: list[Sub] = []
        for line in self._lines.values():
            results.extend(line.find_all_info(sub_info))
        return results

    def search_all_line(self, value: str) -> list[LineBase]:
        return [line for line in self._lines.values() if value in line.name]

    def search_line(self, value: str) -> LineBase | None:
        for line in self._lines.values():
            if value in line.name:
                return line
        return None

    def search_all_sub(self, value: str) -> list[Sub]:
        results: list[Sub] = []
        for line in self._lines.values():
            results.extend(line.search_all(value))
        return results

    def search_sub(self, value: str) -> Sub | None:
        for line in self._lines.values():
            found = line.search(value)
            if found is not None:
                return found
        return None

    def index_of(self, line_name: str) -> int:
        for i, name in enumerate(self._lines.keys()):
            if name == line_name:
                return i
        return -1

    def indexs_of(self, line_name: str) -> list[int]:
        i = self.index_of(line_name)
        return [] if i == -1 else [i]

    def first(self) -> LineBase | None:
        for line in self._lines.values():
            return line
        return None

    def last(self) -> LineBase | None:
        lines = self.assemblage
        return lines[-1] if lines else None

    def to_list(self) -> list[LineBase]:
        return self.assemblage

    def get_long_hash_code(self) -> int:
        h = 0
        for line in self._lines.values():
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

    @property
    def length(self) -> int:
        total = 3
        for line in self._lines.values():
            total += len(line.name) + len(line.get_store_string()) + len(line.text_display) + 6
            for sub in line.subs:
                total += len(sub.name) + len(sub.get_store_string()) + 3
        return total

    @property
    def count(self) -> int:
        return len(self._lines)

    def to_string(self) -> str:
        return "\n".join(lps_string(line) for line in self._lines.values())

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
        return iter(self._lines.values())

    def __str__(self) -> str:
        return self.to_string()

    def __repr__(self) -> str:
        return f"LpsDict(lines={self.count})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, LpsDict):
            return self.get_long_hash_code() == other.get_long_hash_code()
        return NotImplemented

    # ---- C# compatible aliases ----------------------------------------------

    @property
    def Assemblage(self) -> list[LineBase]:
        return self.assemblage

    @Assemblage.setter
    def Assemblage(self, value: Iterable[LineBase]) -> None:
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


# C# compatible alias
LPS_D = LpsDict
