"""Abstract base class shared by :class:`Line` and :class:`LineDict`."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator
from datetime import datetime
from typing import Any, overload

from ..structure.gobj import gbol, gdat, gdbe, gflt, gi64, gint, gobj, gstr
from ..structure.string_structure import StringStructure
from ..utils.escaping import text_dereplace, text_replace
from ..utils.fint64 import FInt64
from ..utils.hashing import get_hash_code
from ..utils.numeric import (
    format_double,
    min_date,
    try_parse_double,
    try_parse_int32,
    try_parse_int64,
    wrap_int64,
)
from .sub import Sub

_UNSET: Any = object()


class LineBase(Sub, ABC):
    """Shared behaviour for :class:`Line` (ordered subs) and :class:`LineDict` (unique-name subs)."""

    _text: str
    comments: str
    _texts: StringStructure | None

    def __init__(self) -> None:
        super().__init__()
        self._text = ""
        self.comments = ""
        self._texts = None

    # ---- storage contract ---------------------------------------------------

    @property
    @abstractmethod
    def subs(self) -> list[Sub]: ...

    @subs.setter
    @abstractmethod
    def subs(self, value: list[Sub]) -> None: ...

    @property
    @abstractmethod
    def count(self) -> int: ...

    @abstractmethod
    def add_sub(self, new_sub: Sub) -> None: ...

    @abstractmethod
    def add_or_replace_sub(self, new_sub: Sub) -> None: ...

    @abstractmethod
    def insert_sub(self, index: int, new_sub: Sub) -> None: ...

    @abstractmethod
    def remove(self, target: Sub | str) -> bool: ...

    @abstractmethod
    def remove_all(self, sub_name: str) -> None: ...

    @abstractmethod
    def remove_at(self, index: int) -> None: ...

    @abstractmethod
    def contains(self, target: Sub | str) -> bool: ...

    @abstractmethod
    def clear(self) -> None: ...

    @abstractmethod
    def at(self, index: int) -> Sub | None: ...

    @abstractmethod
    def find(self, sub_name: str, sub_info: str | None = None) -> Sub | None: ...

    @abstractmethod
    def find_info(self, sub_info: str) -> Sub | None: ...

    @abstractmethod
    def find_all(self, sub_name: str, sub_info: str | None = None) -> list[Sub]: ...

    @abstractmethod
    def find_all_info(self, sub_info: str) -> list[Sub]: ...

    @abstractmethod
    def index_of(self, sub_name: str) -> int: ...

    @abstractmethod
    def indexs_of(self, sub_name: str) -> list[int]: ...

    @abstractmethod
    def __iter__(self) -> Iterator[Sub]: ...

    @abstractmethod
    def clone(self) -> LineBase: ...

    # ---- construction & loading ---------------------------------------------

    def _init_line(
        self,
        name_or_lps: str | LineBase | None,
        info: str | None,
        text_or_subs: str | Iterable[Sub] | None,
        rest: tuple[Any, ...],
    ) -> None:
        if name_or_lps is None:
            return
        if not isinstance(name_or_lps, str):
            self.load(name_or_lps)
        elif info is None:
            self.load(name_or_lps)
        elif text_or_subs is not None and not isinstance(text_or_subs, str):
            text = rest[0] if rest and isinstance(rest[0], str) else ""
            self.load(name_or_lps, info, text, list(text_or_subs))
        else:
            subs_list = [x for x in rest if isinstance(x, Sub)]
            self.load(name_or_lps, info, text_or_subs or "", subs_list)

    def load(
        self,
        name_or_lps: str | LineBase,
        info: str | None = None,
        text: str | None = None,
        subs: Iterable[Sub] | None = None,
    ) -> None:
        """Load from LPS line text, another Line, or ``(name, info, text?, subs?)``."""
        if not isinstance(name_or_lps, str):
            self.name = name_or_lps.name
            self._copy_info_from(name_or_lps)
            self._text = name_or_lps.text
            self.comments = name_or_lps.comments
            self.clear()
            for sub in name_or_lps.subs:
                self.add_sub(sub)
        elif info is None:
            self._parse(name_or_lps)
        else:
            self.name = name_or_lps
            self._set_store_only(text_replace(info))
            self._text = text_replace(text or "")
            self.comments = ""
            self.clear()
            if subs is not None:
                for sub in subs:
                    self.add_sub(sub)
        if self._texts is not None:
            self._texts.invalidate()

    def _parse(self, lps: str) -> None:
        body = lps
        c = lps.find("///")
        if c == -1:
            self.comments = ""
        else:
            self.comments = lps[c + 3 :]
            body = lps[:c]

        self.clear()
        first = body.find(":|")
        if first == -1:
            head = body
            self._text = body
        else:
            head = body[:first]
            pos = first + 2
            while True:
                nxt = body.find(":|", pos)
                if nxt == -1:
                    break
                self.add_sub(Sub.parse(body[pos:nxt]))
                pos = nxt + 2
            self._text = body[pos:]

        hash_idx = head.find("#")
        if hash_idx == -1:
            self.name = head
            self._set_store_only("")
        else:
            self.name = head[:hash_idx]
            self._set_store_only(head[hash_idx + 1 :])

    # ---- text & comments ----------------------------------------------------

    @property
    def text(self) -> str:
        """The storage text part (escaped)."""
        return self._text

    @text.setter
    def text(self, value: str) -> None:
        self._text = value
        if self._texts is not None:
            self._texts.invalidate()

    @property
    def text_display(self) -> str:
        """De-escaped display text (C# ``Line.Text``)."""
        return text_dereplace(self._text)

    @text_display.setter
    def text_display(self, value: str) -> None:
        self.text = text_replace(value)

    def get_text(self) -> str:
        return self.text_display

    @property
    def text_to_int(self) -> int:
        v = try_parse_int32(self._text)
        return 0 if v is None else v

    @text_to_int.setter
    def text_to_int(self, value: int) -> None:
        self.text = str(int(value))

    @property
    def text_to_int64(self) -> int:
        v = try_parse_int64(self._text)
        return 0 if v is None else v

    @text_to_int64.setter
    def text_to_int64(self, value: int) -> None:
        self.text = str(int(value))

    @property
    def text_to_double(self) -> float:
        v = try_parse_double(self._text)
        return 0.0 if v is None else v

    @text_to_double.setter
    def text_to_double(self, value: float) -> None:
        self.text = format_double(float(value))

    @property
    def texts(self) -> StringStructure:
        """The text part viewed as a ``/n``-delimited ``key=value`` dictionary."""
        if self._texts is None:
            def _set(x: str) -> None:
                self._text = x

            self._texts = StringStructure(_set, lambda: self._text)
        return self._texts

    # ---- shared sub operations ----------------------------------------------

    def add_range(self, new_subs: Iterable[Sub]) -> None:
        for sub in new_subs:
            self.add_sub(sub)

    def insert_range(self, index: int, new_subs: Iterable[Sub]) -> None:
        for sub in new_subs:
            self.insert_sub(index, sub)
            index += 1

    def remove_by_name(self, sub_name: str) -> bool:
        return self.remove(sub_name)

    def contains_by_name(self, value: str) -> bool:
        return self.contains(value)

    def find_or_add(self, sub_name: str) -> Sub:
        """Find a sub by name, adding an empty one if missing (C# indexer getter)."""
        existing = self.find(sub_name)
        if existing is not None:
            return existing
        sub = Sub()
        sub.name = sub_name
        self.add_sub(sub)
        return sub

    def get(self, sub_name: str) -> Sub:
        """Alias for ``find_or_add(sub_name)``."""
        return self.find_or_add(sub_name)

    def search_all(self, value: str) -> list[Sub]:
        return [x for x in self.subs if value in x.name]

    def search(self, value: str) -> Sub | None:
        for sub in self.subs:
            if value in sub.name:
                return sub
        return None

    def first_sub(self) -> Sub | None:
        return self.at(0)

    def last_sub(self) -> Sub | None:
        return self.at(-1)

    def to_list(self) -> list[Sub]:
        return list(self.subs)

    # ---- typed sub shorthands -----------------------------------------------

    def get_sub_bool(self, sub_name: str) -> bool:
        sub = self.find(sub_name)
        return sub.get_boolean() if sub is not None else False

    def set_sub_bool(self, sub_name: str, value: bool) -> None:
        self.find_or_add(sub_name).set_boolean(value)

    def get_sub_int(self, sub_name: str, default_value: int = 0) -> int:
        sub = self.find(sub_name)
        return sub.get_integer() if sub is not None else default_value

    def set_sub_int(self, sub_name: str, value: int) -> None:
        self.find_or_add(sub_name).set_integer(value)

    def get_sub_int64(self, sub_name: str, default_value: int = 0) -> int:
        sub = self.find(sub_name)
        return sub.get_integer64() if sub is not None else default_value

    def set_sub_int64(self, sub_name: str, value: int) -> None:
        self.find_or_add(sub_name).set_integer64(value)

    def get_sub_float(self, sub_name: str, default_value: FInt64 | None = None) -> FInt64:
        sub = self.find(sub_name)
        if sub is not None:
            return sub.get_float()
        return FInt64.Zero if default_value is None else default_value

    def set_sub_float(self, sub_name: str, value: FInt64) -> None:
        self.find_or_add(sub_name).set_float(value)

    def get_sub_date_time(self, sub_name: str, default_value: datetime | None = None) -> datetime:
        sub = self.find(sub_name)
        if sub is not None:
            return sub.get_date_time()
        return min_date() if default_value is None else default_value

    def set_sub_date_time(self, sub_name: str, value: datetime) -> None:
        self.find_or_add(sub_name).set_date_time(value)

    def get_sub_string(self, sub_name: str, default_value: str | None = None) -> str | None:
        sub = self.find(sub_name)
        return sub.info_display if sub is not None else default_value

    def set_sub_string(self, sub_name: str, value: str | None) -> None:
        self.find_or_add(sub_name).info_display = "" if value is None else value

    def get_sub_double(self, sub_name: str, default_value: float = 0.0) -> float:
        sub = self.find(sub_name)
        return sub.get_double() if sub is not None else default_value

    def set_sub_double(self, sub_name: str, value: float) -> None:
        self.find_or_add(sub_name).set_double(value)

    # ---- identity & serialization -------------------------------------------

    def get_long_hash_code(self) -> int:
        h = (
            get_hash_code(self.name) * 2
            + get_hash_code(self.get_store_string()) * 3
            + get_hash_code(self._text) * 4
        )
        for sub in self.subs:
            h += sub.get_long_hash_code()
        return wrap_int64(h)

    def to_string(self, sb: list[str] | None = None) -> str:
        """Serialize to ``name#info:|sub:|...text///comments``.

        When ``sb`` is supplied (matching C# ``ToString(StringBuilder)``),
        appends ``"\\n"`` + :meth:`to_lps_string` to ``sb`` and always writes ``:|``.
        Without ``sb``, an empty name & empty info omits the leading ``:|``.
        """
        if sb is not None:
            out = self.to_lps_string()
            sb.append("\n")
            sb.append(out)
            return out
        store = self.get_store_string()
        head = self.name if store == "" else f"{self.name}#{store}"
        if head:
            head += ":|"
        return head + self._tail()

    def to_lps_string(self) -> str:
        """Serialize as written inside an LPS file (``:|`` is always emitted)."""
        store = self.get_store_string()
        head = self.name if store == "" else f"{self.name}#{store}"
        return f"{head}:|{self._tail()}"

    def _tail(self) -> str:
        parts = [sub.to_string() for sub in self.subs]
        if self._text:
            parts.append(self._text)
        if self.comments:
            parts.append("///")
            parts.append(self.comments)
        return "".join(parts)

    # ---- Python container & gobj indexer protocol ---------------------------

    @overload
    def __getitem__(self, key: str) -> Sub: ...
    @overload
    def __getitem__(self, key: int) -> Sub: ...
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
            return self.find_or_add(key)
        if isinstance(key, int) and not isinstance(key, bool):
            sub = self.at(key)
            if sub is None:
                raise IndexError("Line sub index out of range")
            return sub
        if isinstance(key, gstr):
            return self.get_sub_string(key.value)
        if isinstance(key, gbol):
            return self.get_sub_bool(key.value)
        if isinstance(key, gint):
            return self.get_sub_int(key.value)
        if isinstance(key, gi64):
            return self.get_sub_int64(key.value)
        if isinstance(key, gdbe):
            return self.get_sub_double(key.value)
        if isinstance(key, gdat):
            return self.get_sub_date_time(key.value)
        if isinstance(key, gflt):
            return self.get_sub_float(key.value)
        raise TypeError(f"Unsupported key type: {type(key).__name__}")

    def __setitem__(self, key: str | gobj, value: Any) -> None:
        if isinstance(key, str):
            if isinstance(value, Sub):
                self.add_or_replace_sub(value)
            else:
                self.find_or_add(key).info_display = "" if value is None else str(value)
        elif isinstance(key, gstr):
            self.set_sub_string(key.value, value)
        elif isinstance(key, gbol):
            self.set_sub_bool(key.value, value)
        elif isinstance(key, gint):
            self.set_sub_int(key.value, value)
        elif isinstance(key, gi64):
            self.set_sub_int64(key.value, value)
        elif isinstance(key, gdbe):
            self.set_sub_double(key.value, value)
        elif isinstance(key, gdat):
            self.set_sub_date_time(key.value, value)
        elif isinstance(key, gflt):
            self.set_sub_float(key.value, value)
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
            return self.contains(target.value)
        if isinstance(target, (Sub, str)):
            return self.contains(target)
        return False

    def __len__(self) -> int:
        return self.count

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name!r}, subs={self.count})"

    # ---- C# compatible properties & overloaded methods ----------------------

    @property
    def Text(self) -> str:
        return self.text_display

    @Text.setter
    def Text(self, value: str) -> None:
        self.text_display = value

    @property
    def TextToInt(self) -> int:
        return self.text_to_int

    @TextToInt.setter
    def TextToInt(self, value: int) -> None:
        self.text_to_int = value

    @property
    def TextToInt64(self) -> int:
        return self.text_to_int64

    @TextToInt64.setter
    def TextToInt64(self, value: int) -> None:
        self.text_to_int64 = value

    @property
    def TextToDouble(self) -> float:
        return self.text_to_double

    @TextToDouble.setter
    def TextToDouble(self, value: float) -> None:
        self.text_to_double = value

    @property
    def Comments(self) -> str:
        return self.comments

    @Comments.setter
    def Comments(self, value: str) -> None:
        self.comments = value

    @property
    def Texts(self) -> StringStructure:
        return self.texts

    @property
    def Subs(self) -> list[Sub]:
        return self.subs

    @Subs.setter
    def Subs(self, value: list[Sub]) -> None:
        self.subs = value

    @property
    def Count(self) -> int:
        return self.count

    # C# overloaded Get*/Set* (0-arg operates on self, subName arg operates on child Sub)
    def GetString(self, sub_name: str = _UNSET, default_value: str | None = None) -> str | None:
        if sub_name is _UNSET:
            return super().get_string()
        return self.get_sub_string(sub_name, default_value)

    def SetString(self, arg1: str, arg2: str | None = _UNSET) -> None:
        if arg2 is _UNSET:
            super().set_string(arg1)
        else:
            self.set_sub_string(arg1, arg2)

    def GetDouble(self, sub_name: str = _UNSET, default_value: float = 0.0) -> float:
        if sub_name is _UNSET:
            return super().get_double()
        return self.get_sub_double(sub_name, default_value)

    def SetDouble(self, arg1: str | float, arg2: float = _UNSET) -> None:
        if arg2 is _UNSET:
            super().set_double(float(arg1))
        else:
            self.set_sub_double(str(arg1), arg2)

    def GetFloat(self, sub_name: str = _UNSET, default_value: FInt64 | None = None) -> FInt64:
        if sub_name is _UNSET:
            return super().get_float()
        return self.get_sub_float(sub_name, default_value)

    def SetFloat(self, arg1: str | FInt64, arg2: FInt64 = _UNSET) -> None:
        if arg2 is _UNSET:
            super().set_float(arg1)  # type: ignore[arg-type]
        else:
            self.set_sub_float(str(arg1), arg2)

    def GetDateTime(self, sub_name: str = _UNSET, default_value: datetime | None = None) -> datetime:
        if sub_name is _UNSET:
            return super().get_date_time()
        return self.get_sub_date_time(sub_name, default_value)

    def SetDateTime(self, arg1: str | datetime, arg2: datetime = _UNSET) -> None:
        if arg2 is _UNSET:
            super().set_date_time(arg1)  # type: ignore[arg-type]
        else:
            self.set_sub_date_time(str(arg1), arg2)

    GetBool = get_sub_bool
    SetBool = set_sub_bool
    GetInt = get_sub_int
    SetInt = set_sub_int
    GetInt64 = get_sub_int64
    SetInt64 = set_sub_int64

    GetText = get_text
    Add = lambda self, new_sub: self.add_sub(new_sub)
    AddSub = lambda self, new_sub: self.add_sub(new_sub)
    AddorReplaceSub = lambda self, new_sub: self.add_or_replace_sub(new_sub)
    AddRange = add_range
    InsertSub = lambda self, index, new_sub: self.insert_sub(index, new_sub)
    InsertRange = insert_range
    Remove = lambda self, target: self.remove(target)
    RemoveAll = lambda self, sub_name: self.remove_all(sub_name)
    RemoveAt = lambda self, index: self.remove_at(index)
    Contains = lambda self, target: self.contains(target)
    Find = lambda self, sub_name, sub_info=None: self.find(sub_name, sub_info)
    FindInfo = lambda self, sub_info: self.find_info(sub_info)
    FindAll = lambda self, sub_name, sub_info=None: self.find_all(sub_name, sub_info)
    FindAllInfo = lambda self, sub_info: self.find_all_info(sub_info)
    FindorAdd = find_or_add
    Search = search
    SearchAll = search_all
    IndexOf = lambda self, sub_name: self.index_of(sub_name)
    IndexsOf = lambda self, sub_name: self.indexs_of(sub_name)
    Clear = lambda self: self.clear()
    ToList = to_list
    ToString = to_string
    ToLpsString = to_lps_string
    Load = load
    GetLongHashCode = get_long_hash_code
    Clone = lambda self: self.clone()
