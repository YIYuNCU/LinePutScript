"""``/n``-delimited ``key=value`` dictionary view matching C# ``StringStructure``."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Any, overload

from ..utils.escaping import text_dereplace, text_replace
from ..utils.fint64 import FInt64
from ..utils.numeric import date_to_ticks, format_double, min_date
from .gobj import gbol, gdat, gdbe, gflt, gi64, gint, gobj, gstr
from .set_object import str_to_bool, str_to_date, str_to_double, str_to_int, str_to_int64


class StringStructure:
    """A ``key=value`` dictionary stored inside one string with ``/n`` terminators.

    Used by ``Sub.infos`` and ``Line.texts``. Supports both Pythonic mapping
    operations and C# ``IGetOBJ`` / ``gobj`` typed indexing.
    """

    __slots__ = ("_setstr", "_getstr", "single", "_cache")

    def __init__(
        self,
        setstr: Callable[[str], None],
        getstr: Callable[[], str],
        single: bool = True,
    ) -> None:
        self._setstr = setstr
        self._getstr = getstr
        self.single = single
        self._cache: dict[str, str] | None = None

    @property
    def Single(self) -> bool:
        return self.single

    @Single.setter
    def Single(self, value: bool) -> None:
        self.single = value

    def invalidate(self) -> None:
        """Drop the parsed cache when the underlying string changed externally."""
        self._cache = None

    def _get_cache(self) -> dict[str, str]:
        if not self.single or self._cache is None:
            data: dict[str, str] = {}
            raw = self._getstr()
            pos = 0
            length = len(raw)
            while pos < length:
                end = raw.find("/n", pos)
                if end == -1:
                    end = length
                eq = raw.find("=", pos, end)
                if eq != -1:
                    data[raw[pos:eq]] = raw[eq + 1 : end]
                pos = end + 2
            self._cache = data
        return self._cache

    def _write(self, data: dict[str, str]) -> None:
        out = "".join(f"{k}={v}/n" for k, v in data.items())
        self._setstr(out)

    def _raw(self, key: str) -> str | None:
        return self._get_cache().get(key)

    # ---- typed accessors ----------------------------------------------------

    def get_string(self, key: str, default_value: str | None = None) -> str | None:
        raw = self._raw(key)
        if raw is not None:
            return text_dereplace(raw).replace("/!n", "\n")
        return default_value

    def set_string(self, key: str, value: str | None) -> None:
        c = self._get_cache()
        if value is None:
            c.pop(key, None)
        else:
            c[key] = text_replace(value.replace("\n", "/!n"))
        self._write(c)

    def add(self, key: str, value: str | None) -> None:
        """Dictionary-style add: escapes value without special newline replacement."""
        c = self._get_cache()
        if value is None:
            c.pop(key, None)
        else:
            c[key] = text_replace(value)
        self._write(c)

    def get(self, key: str) -> str:
        val = self.get_string(key)
        return "" if val is None else val

    def set(self, key: str, value: str | None) -> None:
        self.set_string(key, value)

    def get_bool(self, key: str, default_value: bool = False) -> bool:
        raw = self._raw(key)
        return str_to_bool(raw) if raw is not None else default_value

    def set_bool(self, key: str, value: bool) -> None:
        self.set_string(key, "true" if value else "false")

    def get_int(self, key: str, default_value: int = 0) -> int:
        raw = self._raw(key)
        return str_to_int(raw) if raw is not None else default_value

    def set_int(self, key: str, value: int) -> None:
        self.set_string(key, str(int(math.trunc(value))))

    def get_int64(self, key: str, default_value: int = 0) -> int:
        raw = self._raw(key)
        return str_to_int64(raw) if raw is not None else default_value

    def set_int64(self, key: str, value: int) -> None:
        self.set_string(key, str(int(value)))

    def get_float(self, key: str, default_value: FInt64 | None = None) -> FInt64:
        raw = self._raw(key)
        if raw is not None:
            return FInt64.parse(raw)
        return FInt64.Zero if default_value is None else default_value

    def set_float(self, key: str, value: FInt64) -> None:
        fval = value if isinstance(value, FInt64) else FInt64.from_object(value)
        self.set_string(key, fval.to_store_string())

    def get_date_time(self, key: str, default_value: datetime | None = None) -> datetime:
        raw = self._raw(key)
        if raw is not None:
            return str_to_date(raw)
        return min_date() if default_value is None else default_value

    def set_date_time(self, key: str, value: datetime) -> None:
        self.set_string(key, str(date_to_ticks(value)))

    def get_double(self, key: str, default_value: float = 0.0) -> float:
        raw = self._raw(key)
        return str_to_double(raw) if raw is not None else default_value

    def set_double(self, key: str, value: float) -> None:
        self.set_string(key, format_double(float(value)))

    # ---- collection operations ----------------------------------------------

    def contains_key(self, key: str) -> bool:
        return key in self._get_cache()

    @property
    def keys(self) -> list[str]:
        return list(self._get_cache().keys())

    @property
    def values(self) -> list[str]:
        return list(self._get_cache().values())

    def items(self) -> list[tuple[str, str]]:
        return list(self._get_cache().items())

    @property
    def count(self) -> int:
        return len(self._get_cache())

    def clear(self) -> None:
        self._cache = None
        self._setstr("")

    def remove(self, key: str) -> bool:
        c = self._get_cache()
        if key not in c:
            return False
        del c[key]
        self._write(c)
        return True

    # ---- Python mapping & gobj indexer protocol -----------------------------

    @overload
    def __getitem__(self, key: str) -> str: ...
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

    def __getitem__(self, key: str | gobj) -> Any:
        if isinstance(key, str):
            return self.get(key)
        if isinstance(key, gstr):
            return self.get_string(key.value)
        if isinstance(key, gbol):
            return self.get_bool(key.value)
        if isinstance(key, gint):
            return self.get_int(key.value)
        if isinstance(key, gi64):
            return self.get_int64(key.value)
        if isinstance(key, gdbe):
            return self.get_double(key.value)
        if isinstance(key, gdat):
            return self.get_date_time(key.value)
        if isinstance(key, gflt):
            return self.get_float(key.value)
        raise TypeError(f"Unsupported key type: {type(key).__name__}")

    def __setitem__(self, key: str | gobj, value: Any) -> None:
        if isinstance(key, str):
            self.set_string(key, value)
        elif isinstance(key, gstr):
            self.set_string(key.value, value)
        elif isinstance(key, gbol):
            self.set_bool(key.value, value)
        elif isinstance(key, gint):
            self.set_int(key.value, value)
        elif isinstance(key, gi64):
            self.set_int64(key.value, value)
        elif isinstance(key, gdbe):
            self.set_double(key.value, value)
        elif isinstance(key, gdat):
            self.set_date_time(key.value, value)
        elif isinstance(key, gflt):
            self.set_float(key.value, value)
        else:
            raise TypeError(f"Unsupported key type: {type(key).__name__}")

    def __delitem__(self, key: str) -> None:
        if not self.remove(key):
            raise KeyError(key)

    def __contains__(self, key: object) -> bool:
        if isinstance(key, gobj):
            return self.contains_key(key.value)
        return isinstance(key, str) and self.contains_key(key)

    def __len__(self) -> int:
        return self.count

    def __iter__(self) -> Iterator[tuple[str, str]]:
        return iter(self._get_cache().items())

    def __str__(self) -> str:
        return self._getstr()

    def __repr__(self) -> str:
        return f"StringStructure({self._get_cache()!r})"

    # ---- C# compatible aliases ----------------------------------------------

    @property
    def Keys(self) -> list[str]:
        return self.keys

    @property
    def Values(self) -> list[str]:
        return self.values

    @property
    def Count(self) -> int:
        return self.count

    GetString = get_string
    SetString = set_string
    Add = add
    GetBool = get_bool
    SetBool = set_bool
    GetInt = get_int
    SetInt = set_int
    GetInt64 = get_int64
    SetInt64 = set_int64
    GetFloat = get_float
    SetFloat = set_float
    GetDateTime = get_date_time
    SetDateTime = set_date_time
    GetDouble = get_double
    SetDouble = set_double
    ContainsKey = contains_key
    Clear = clear
    Remove = remove
    ToString = __str__
