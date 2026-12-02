"""Base LinePutScript unit: ``Sub`` (``name#info:|``)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Any, overload

from ..structure.set_object import (
    SetObject,
    str_to_bool,
    str_to_date,
    str_to_double,
    str_to_int,
    str_to_int64,
)
from ..structure.string_structure import StringStructure
from ..utils.escaping import text_dereplace, text_replace
from ..utils.fint64 import FInt64
from ..utils.hashing import get_hash_code, get_hash_code32
from ..utils.numeric import try_parse_int64, wrap_int32, wrap_int64
from ..utils.parsing import split_limited


class _HybridHashCodeDescriptor:
    """Allows ``Sub.GetHashCode("text")`` (64-bit) AND ``sub.GetHashCode()`` (32-bit)."""

    def __get__(self, obj: Sub | None, objtype: type | None = None) -> Callable[..., int]:
        if obj is None:
            return get_hash_code
        return obj.get_hash_code


class Sub:
    """Smallest LinePutScript unit: a name plus one value (``name#info:|``).

    The value is kept as the escaped storage string it was read from; the first
    typed write (``set_integer``, ``info_to_double = ...``) promotes it into a
    :class:`SetObject` so typed reads of the same kind avoid text conversion.
    """

    name: str
    _info: str
    _obj: SetObject | None
    _infos: StringStructure | None

    @overload
    def __init__(self) -> None: ...
    @overload
    def __init__(self, name_or_lps: str) -> None: ...
    @overload
    def __init__(self, name_or_lps: Sub) -> None: ...
    @overload
    def __init__(self, name_or_lps: str, info: str | SetObject, *rest: str) -> None: ...

    def __init__(
        self,
        name_or_lps: str | Sub | None = None,
        info: str | SetObject | None = None,
        *rest: str,
    ) -> None:
        self.name = ""
        self._info = ""
        self._obj = None
        self._infos = None

        if name_or_lps is None:
            return
        if not isinstance(name_or_lps, str):
            self.name = name_or_lps.name
            self._copy_info_from(name_or_lps)
        elif info is None:
            self.load(name_or_lps)
        else:
            self.name = name_or_lps
            if isinstance(info, SetObject):
                self._obj = info
            elif rest:
                parts = [text_replace(info)]
                parts.extend(text_replace(s) for s in rest)
                self._info = ",".join(parts).rstrip(",")
            else:
                self._info = text_replace(info)

    @classmethod
    def from_store(cls, name: str, store: str) -> Sub:
        """Fast construction from an already-escaped storage string."""
        sub = cls()
        sub.name = name
        sub._info = store
        return sub

    @classmethod
    def parse(cls, lps: str) -> Sub:
        """Parse one ``name#info`` segment of a line (info is already escaped)."""
        p = lps.find("#")
        if p == -1:
            return cls.from_store(lps, "")
        return cls.from_store(lps[:p], lps[p + 1 :])

    # ---- raw access ---------------------------------------------------------

    def get_store_string(self) -> str:
        """The escaped text as written to a file."""
        return self._info if self._obj is None else self._obj.get_store_string()

    @property
    def _raw(self) -> str:
        """Human-readable text of the value before de-escaping."""
        return self._info if self._obj is None else self._obj.get_string()

    @property
    def info_object(self) -> SetObject:
        """The underlying typed value container (shared with this Sub)."""
        if self._obj is None:
            self._obj = SetObject(self._info)
        return self._obj

    def _set_raw(self, value: str) -> None:
        if self._obj is not None:
            self._obj.set_string(value)
        else:
            self._info = value

    def _changed(self) -> None:
        if self._infos is not None:
            self._infos.invalidate()

    def _copy_info_from(self, other: Any) -> None:
        if isinstance(other, Sub) and other._obj is not None:
            self._obj = other._obj.clone()
            self._info = ""
        else:
            self._obj = None
            self._info = other.info
        self._changed()

    def _set_store_only(self, store: str) -> None:
        self._obj = None
        self._info = store
        self._changed()

    # ---- typed getters ------------------------------------------------------

    def get_string(self) -> str:
        return self.info_display

    def get_integer(self) -> int:
        return str_to_int(self._info) if self._obj is None else self._obj.get_integer()

    def get_integer64(self) -> int:
        return str_to_int64(self._info) if self._obj is None else self._obj.get_integer64()

    def get_double(self) -> float:
        return str_to_double(self._info) if self._obj is None else self._obj.get_double()

    def get_float(self) -> FInt64:
        return FInt64.parse(self._info) if self._obj is None else self._obj.get_float()

    def get_date_time(self) -> datetime:
        return str_to_date(self._info) if self._obj is None else self._obj.get_date_time()

    def get_boolean(self) -> bool:
        return str_to_bool(self._info) if self._obj is None else self._obj.get_boolean()

    # ---- typed setters ------------------------------------------------------

    def set_string(self, value: str) -> None:
        self.info_display = value

    def set_integer(self, value: int) -> None:
        if self._obj is None:
            self._obj = SetObject.from_int(value)
        else:
            self._obj.set_integer(value)
        self._changed()

    def set_integer64(self, value: int) -> None:
        if self._obj is None:
            self._obj = SetObject.from_int64(value)
        else:
            self._obj.set_integer64(value)
        self._changed()

    def set_double(self, value: float) -> None:
        if self._obj is None:
            self._obj = SetObject.from_double(value)
        else:
            self._obj.set_double(value)
        self._changed()

    def set_float(self, value: FInt64) -> None:
        if self._obj is None:
            self._obj = SetObject.from_float(value)
        else:
            self._obj.set_float(value)
        self._changed()

    def set_date_time(self, value: datetime) -> None:
        if self._obj is None:
            self._obj = SetObject.from_date_time(value)
        else:
            self._obj.set_date_time(value)
        self._changed()

    def set_boolean(self, value: bool) -> None:
        if self._obj is None:
            self._obj = SetObject.from_boolean(value)
        else:
            self._obj.set_boolean(value)
        self._changed()

    # ---- properties ---------------------------------------------------------

    @property
    def info(self) -> str:
        """The storage string (escaped)."""
        return self.get_store_string()

    @info.setter
    def info(self, value: str | SetObject) -> None:
        if isinstance(value, SetObject):
            self._obj = value
            self._info = ""
            self._changed()
        else:
            self._set_raw(value)
            self._changed()

    @property
    def info_display(self) -> str:
        """De-escaped display text (C# ``Sub.Info``)."""
        return text_dereplace(self._raw)

    @info_display.setter
    def info_display(self, value: str) -> None:
        self.info = text_replace(value)

    @property
    def info_to_int(self) -> int:
        return self.get_integer()

    @info_to_int.setter
    def info_to_int(self, value: int) -> None:
        self.set_integer(value)

    @property
    def info_to_int64(self) -> int:
        return self.get_integer64()

    @info_to_int64.setter
    def info_to_int64(self, value: int) -> None:
        self.set_integer64(value)

    @property
    def info_to_double(self) -> float:
        return self.get_double()

    @info_to_double.setter
    def info_to_double(self, value: float) -> None:
        self.set_double(value)

    @property
    def info_to_boolean(self) -> bool:
        return self.get_boolean()

    @info_to_boolean.setter
    def info_to_boolean(self, value: bool) -> None:
        self.set_boolean(value)

    @property
    def id(self) -> int:
        """Numeric name as int64, or its 64-bit hash when not numeric (C# ``Sub.ID``)."""
        parsed = try_parse_int64(self.name)
        return parsed if parsed is not None else get_hash_code(self.name)

    @id.setter
    def id(self, value: int) -> None:
        self.name = str(value)

    @property
    def infos(self) -> StringStructure:
        """The value viewed as a ``/n``-delimited ``key=value`` dictionary."""
        if self._infos is None:
            self._infos = StringStructure(self._set_raw, lambda: self._raw)
        return self._infos

    # ---- loading & splitting ------------------------------------------------

    def load(self, name_or_lps: str, info: str | None = None) -> None:
        """Load from ``name#info`` LPS text or from ``(name, display_info)``."""
        if info is None:
            p = name_or_lps.find("#")
            if p == -1:
                self.name = name_or_lps
                self._set_store_only("")
            else:
                self.name = name_or_lps[:p]
                self._set_store_only(name_or_lps[p + 1 :])
        else:
            self.name = name_or_lps
            self._set_store_only(text_replace(info))

    def set(self, other: Sub) -> None:
        """Copy name and value from another Sub."""
        self.name = other.name
        self._copy_info_from(other)

    def get_info(self) -> str:
        return self.info_display

    def get_infos(self) -> list[str]:
        """Return comma-separated parts of the value, de-escaped, skipping empty parts."""
        raw = self._raw
        if not raw:
            return []
        return [text_dereplace(part) for part in raw.split(",") if part]

    def first(self) -> str | None:
        infos = self.get_infos()
        return infos[0] if infos else None

    def last(self) -> str | None:
        infos = self.get_infos()
        return infos[-1] if infos else None

    # ---- identity & serialization -------------------------------------------

    def get_long_hash_code(self) -> int:
        """64-bit content hash wrapping like C# unchecked ``long`` arithmetic."""
        return wrap_int64(get_hash_code(self.name) * 2 + get_hash_code(self.get_store_string()) * 3)

    def get_hash_code(self) -> int:
        """Low 32 bits of ``get_long_hash_code()`` as a signed 32-bit int."""
        return wrap_int32(self.get_long_hash_code())

    def equals(self, other: object) -> bool:
        if not isinstance(other, Sub):
            return False
        return other.get_long_hash_code() == self.get_long_hash_code()

    def compare_to(self, other: Sub | None) -> int:
        if other is None:
            return -1
        if self.name != other.name:
            return -1 if self.name < other.name else 1
        a, b = self.info_display, other.info_display
        return -1 if a < b else (1 if a > b else 0)

    def clone(self) -> Sub:
        return Sub(self)

    def to_string(self) -> str:
        store = self.get_store_string()
        return f"{self.name}:|" if store == "" else f"{self.name}#{store}:|"

    # ---- Python dunders -----------------------------------------------------

    def __str__(self) -> str:
        return self.to_string()

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name!r}, {self.info_display!r})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Sub):
            return self.equals(other)
        return NotImplemented

    def __iter__(self) -> Iterator[Any]:
        return iter(self.get_infos())

    # ---- static helpers (C# Sub static methods) -----------------------------

    @staticmethod
    def split(text: str, separator: str, count: int = -1) -> list[str]:
        return split_limited(text, separator, count)

    @staticmethod
    def text_replace(text: str | None) -> str:
        return text_replace(text)

    @staticmethod
    def text_dereplace(text: str | None) -> str:
        return text_dereplace(text)

    @staticmethod
    def hash_code(text: str) -> int:
        return get_hash_code(text)

    @staticmethod
    def hash_code32(text: str) -> int:
        return get_hash_code32(text)

    # ---- C# compatible aliases ----------------------------------------------

    @property
    def Name(self) -> str:
        return self.name

    @Name.setter
    def Name(self, value: str) -> None:
        self.name = value

    @property
    def Info(self) -> str:
        return self.info_display

    @Info.setter
    def Info(self, value: str) -> None:
        self.info_display = value

    @property
    def InfoToInt(self) -> int:
        return self.info_to_int

    @InfoToInt.setter
    def InfoToInt(self, value: int) -> None:
        self.info_to_int = value

    @property
    def InfoToInt64(self) -> int:
        return self.info_to_int64

    @InfoToInt64.setter
    def InfoToInt64(self, value: int) -> None:
        self.info_to_int64 = value

    @property
    def InfoToDouble(self) -> float:
        return self.info_to_double

    @InfoToDouble.setter
    def InfoToDouble(self, value: float) -> None:
        self.info_to_double = value

    @property
    def InfoToBoolean(self) -> bool:
        return self.info_to_boolean

    @InfoToBoolean.setter
    def InfoToBoolean(self, value: bool) -> None:
        self.info_to_boolean = value

    @property
    def ID(self) -> int:
        return self.id

    @ID.setter
    def ID(self, value: int) -> None:
        self.id = value

    @property
    def Infos(self) -> StringStructure:
        return self.infos

    GetStoreString = get_store_string
    GetString = get_string
    GetInteger = get_integer
    GetInteger64 = get_integer64
    GetDouble = get_double
    GetFloat = get_float
    GetDateTime = get_date_time
    GetBoolean = get_boolean
    SetString = set_string
    SetInteger = set_integer
    SetInteger64 = set_integer64
    SetDouble = set_double
    SetFloat = set_float
    SetDateTime = set_date_time
    SetBoolean = set_boolean
    Load = load
    Set = set
    GetInfo = get_info
    GetInfos = get_infos
    First = first
    Last = last
    GetLongHashCode = get_long_hash_code
    GetHashCode = _HybridHashCodeDescriptor()
    Equals = equals
    CompareTo = compare_to
    Clone = clone
    ToString = to_string
    Split = split
    TextReplace = text_replace
    TextDeReplace = text_dereplace
    GetHashCode32 = hash_code32
