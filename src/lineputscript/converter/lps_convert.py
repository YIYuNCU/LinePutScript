"""Dataclass and object serializer/deserializer matching C# ``LPSConvert``."""

from __future__ import annotations

import dataclasses
import inspect
import sys
import types
import typing
from collections.abc import Iterable, Mapping
from datetime import datetime
from enum import Enum
from typing import Annotated, Any, TypeVar, Union, get_args, get_origin, get_type_hints

from ..core.line import Line
from ..core.line_base import LineBase
from ..core.lps import LPS
from ..core.lps_dict import LpsDict
from ..core.lps_document import LpsDocument
from ..core.sub import Sub
from ..structure.set_object import str_to_bool, str_to_date, str_to_double, str_to_int, str_to_int64
from ..utils.escaping import text_dereplace, text_replace
from ..utils.fint64 import FInt64
from ..utils.numeric import date_to_ticks, format_double, min_date, ticks_to_date, try_parse_int64
from .line_attribute import (
    LINE_ATTRIBUTE_KEY,
    ConvertFunction,
    ConvertType,
    LineAttribute,
)

T = TypeVar("T")


def _unwrap_annotated(tp: Any) -> tuple[Any, list[LineAttribute]]:
    """Unwrap ``Annotated[T, LineAttribute(...)]`` into ``(T, [attrs])``."""
    attrs: list[LineAttribute] = []
    while get_origin(tp) is Annotated:
        args = get_args(tp)
        tp = args[0]
        for meta in args[1:]:
            if isinstance(meta, LineAttribute):
                attrs.append(meta)
    return tp, attrs


def _unwrap_optional(tp: Any) -> tuple[Any, bool]:
    """Unwrap ``Optional[T]`` / ``T | None`` into ``(T, is_optional)``."""
    origin = get_origin(tp)
    if origin is Union or origin is types.UnionType:
        args = get_args(tp)
        non_none = [a for a in args if a is not type(None)]
        if len(non_none) == 1 and len(non_none) < len(args):
            return non_none[0], True
    return tp, False


def _is_class_type(tp: Any) -> bool:
    if not isinstance(tp, type):
        return False
    if issubclass(tp, (str, bytes, int, float, bool, datetime, FInt64, Enum, list, tuple, set, dict)):
        return False
    return True


def _build_eval_namespaces(cls: type[Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build (globalns, localns) for resolving PEP 563 string annotations."""
    mod = sys.modules.get(cls.__module__)
    globalns: dict[str, Any] = dict(vars(mod)) if mod is not None else {}
    localns: dict[str, Any] = {}
    frame = inspect.currentframe()
    try:
        cur = frame.f_back if frame is not None else None
        depth = 0
        while cur is not None and depth < 16:
            if cur.f_globals is not globals():
                for k, v in cur.f_locals.items():
                    if k not in localns:
                        localns[k] = v
            cur = cur.f_back
            depth += 1
    finally:
        del frame
    return globalns, localns


def _resolve_hints(cls: type[Any]) -> dict[str, Any]:
    """Resolve type annotations for ``cls``, supporting local classes under PEP 563."""
    try:
        return get_type_hints(cls, include_extras=True)
    except Exception:
        pass

    globalns, localns = _build_eval_namespaces(cls)
    try:
        return get_type_hints(cls, globalns=globalns, localns=localns, include_extras=True)
    except Exception:
        pass

    # Per-field fallback so one unresolvable forward ref doesn't break other fields.
    raw_ann = getattr(cls, "__annotations__", {})
    resolved: dict[str, Any] = {}
    for name, ann in raw_ann.items():
        if isinstance(ann, str):
            try:
                resolved[name] = eval(ann, globalns, localns)
            except Exception:
                resolved[name] = Any
        else:
            resolved[name] = ann
    return resolved


def _resolve_field_specs(
    cls: type[Any],
    convert_none_line_attribute: bool | None,
) -> list[tuple[str, Any, LineAttribute | None]]:
    """Return ``(field_name, field_type, line_attribute)`` specs for ``cls``."""
    hints = _resolve_hints(cls)

    is_dc = dataclasses.is_dataclass(cls)
    effective_include_unannotated = (
        is_dc if convert_none_line_attribute is None else convert_none_line_attribute
    )

    specs: list[tuple[str, Any, LineAttribute | None]] = []
    if is_dc:
        for f in dataclasses.fields(cls):
            raw_type = hints.get(f.name, Any)
            if raw_type is Any:
                if f.default is not dataclasses.MISSING and f.default is not None:
                    raw_type = type(f.default)
                elif f.default_factory is not dataclasses.MISSING:
                    try:
                        raw_type = type(f.default_factory())
                    except Exception:
                        raw_type = Any
            unwrapped_type, ann_attrs = _unwrap_annotated(raw_type)
            meta_attr = f.metadata.get(LINE_ATTRIBUTE_KEY)
            all_attrs: list[LineAttribute] = []
            if isinstance(meta_attr, LineAttribute):
                all_attrs.append(meta_attr)
            all_attrs.extend(ann_attrs)

            combined: LineAttribute | None = None
            for a in all_attrs:
                combined = a if combined is None else LineAttribute.combine(combined, a)

            if combined is not None:
                if combined.ignore:
                    continue
                specs.append((f.name, unwrapped_type, combined))
            elif effective_include_unannotated:
                specs.append((f.name, unwrapped_type, None))
    else:
        for name, raw_type in hints.items():
            if name.startswith("_"):
                continue
            unwrapped_type, ann_attrs = _unwrap_annotated(raw_type)
            combined = None
            for a in ann_attrs:
                combined = a if combined is None else LineAttribute.combine(combined, a)
            if combined is not None:
                if combined.ignore:
                    continue
                specs.append((name, unwrapped_type, combined))
            elif effective_include_unannotated:
                specs.append((name, unwrapped_type, None))
    return specs


def _invoke_converter(
    converter: type[ConvertFunction] | ConvertFunction,
    value: Any,
) -> str:
    inst = converter() if isinstance(converter, type) else converter
    return inst.convert(value)


def _invoke_converter_back(
    converter: type[ConvertFunction] | ConvertFunction,
    info: str,
) -> Any:
    inst = converter() if isinstance(converter, type) else converter
    return inst.convert_back(info)


def _instantiate_empty(cls: type[Any]) -> Any:
    """Create a default instance of ``cls`` (supports dataclasses with required fields)."""
    try:
        return cls()
    except TypeError:
        if dataclasses.is_dataclass(cls):
            obj = cls.__new__(cls)
            for f in dataclasses.fields(cls):
                if f.default is not dataclasses.MISSING:
                    setattr(obj, f.name, f.default)
                elif f.default_factory is not dataclasses.MISSING:
                    setattr(obj, f.name, f.default_factory())
                else:
                    setattr(obj, f.name, None)
            return obj
        return cls.__new__(cls)


class LPSConvert:
    """Serialization/deserialization between Python dataclasses/objects and LPS.

    Matches C# ``LinePutScript.Converter.LPSConvert`` wire format (including
    ``/null``, ``deflinename``, comma-separated lists, ``/n``-separated dicts,
    .NET ticks for ``datetime``, and raw ``FInt64`` store strings).
    """

    ConvertType = ConvertType
    ConvertFunction = ConvertFunction

    @staticmethod
    def get_object_convert_type(
        value_type: Any,
        att: LineAttribute | None = None,
    ) -> ConvertType:
        """Infer the :class:`ConvertType` for a Python type annotation or class."""
        ct = ConvertType.DEFAULT if att is None else att.convert_type
        if ct != ConvertType.DEFAULT:
            return ct
        if att is not None and att.converter is not None:
            return ConvertType.CONVERTER

        tp, _ = _unwrap_annotated(value_type)
        tp, _ = _unwrap_optional(tp)
        origin = get_origin(tp)

        if origin is not None:
            if isinstance(origin, type):
                if issubclass(origin, Mapping):
                    return ConvertType.TO_DICTIONARY
                if issubclass(origin, (list, set, frozenset)):
                    return ConvertType.TO_LIST
                if issubclass(origin, tuple):
                    return ConvertType.TO_ARRAY
            tp = origin

        if not isinstance(tp, type):
            return ConvertType.TO_STRING

        if issubclass(tp, datetime):
            return ConvertType.TO_DATETIME
        if issubclass(tp, FInt64):
            return ConvertType.TO_FLOAT
        if issubclass(tp, Enum):
            return ConvertType.TO_ENUM
        if issubclass(tp, (str, bool, int, float)):
            return ConvertType.TO_STRING
        if issubclass(tp, Mapping):
            return ConvertType.TO_DICTIONARY
        if issubclass(tp, (list, set, frozenset)):
            return ConvertType.TO_LIST
        if issubclass(tp, tuple):
            return ConvertType.TO_ARRAY
        return ConvertType.CLASS

    @staticmethod
    def get_object_is_string(convert_type: ConvertType) -> bool:
        return convert_type not in (ConvertType.CLASS, ConvertType.TO_DICTIONARY)

    @classmethod
    def get_object_string(
        cls,
        value: Any,
        convert_type: ConvertType = ConvertType.DEFAULT,
        att: LineAttribute | None = None,
        convert_none_line_attribute: bool | None = None,
    ) -> str:
        """Serialize any value to a storage-escaped string."""
        if value is None:
            return "/null"
        if att is not None and att.ignore:
            return ""

        ct = (
            cls.get_object_convert_type(type(value), att)
            if convert_type == ConvertType.DEFAULT
            else convert_type
        )
        effective_cnla = (
            att.convert_none_line_attribute
            if (att is not None and att.convert_none_line_attribute is not None)
            else convert_none_line_attribute
        )

        if ct == ConvertType.CLASS:
            line_cls = att.iline_type if (att is not None and att.iline_type is not None) else Line
            line_name = att.name if (att is not None and att.name is not None) else "deflinename"
            line = cls.serialize_object_to_line(
                value,
                line_name,
                line_cls=line_cls,
                force_to_string=True,
                convert_none_line_attribute=effective_cnla,
            )
            return text_replace(line.to_string())

        if ct == ConvertType.CONVERTER:
            if att is not None and att.converter is not None:
                return _invoke_converter(att.converter, value)
            return text_replace(str(value))

        if ct == ConvertType.TO_DATETIME:
            return str(date_to_ticks(value))

        if ct == ConvertType.TO_FLOAT:
            fval = value if isinstance(value, FInt64) else FInt64.from_object(value)
            return fval.to_store_string()

        if ct == ConvertType.TO_ENUM:
            return text_replace(value.name if isinstance(value, Enum) else str(value))

        if ct in (ConvertType.TO_ARRAY, ConvertType.TO_LIST):
            parts = [
                text_replace(
                    cls.get_object_string(
                        item, convert_none_line_attribute=effective_cnla
                    )
                )
                for item in value
            ]
            return ",".join(parts)

        if ct == ConvertType.TO_DICTIONARY:
            entries: list[str] = []
            for k, v in value.items():
                ks = text_replace(
                    cls.get_object_string(k, convert_none_line_attribute=effective_cnla)
                )
                vs = (
                    ""
                    if v is None
                    else text_replace(
                        cls.get_object_string(v, convert_none_line_attribute=effective_cnla)
                    )
                )
                entries.append(f"{ks}={vs}")
            return "/n".join(entries)

        # TO_STRING / primitives
        if isinstance(value, bool):
            return "True" if value else "False"
        if isinstance(value, float):
            return format_double(value)
        return text_replace(str(value))

    @classmethod
    def get_object_line(
        cls,
        value: Any,
        line_name: str,
        *,
        line_cls: type[LineBase] = Line,
        convert_type: ConvertType = ConvertType.DEFAULT,
        att: LineAttribute | None = None,
        convert_none_line_attribute: bool | None = None,
    ) -> LineBase:
        """Serialize a value into a ``LineBase`` instance."""
        name = att.name if (att is not None and att.name is not None) else line_name
        line = line_cls()
        line.name = name

        if value is None:
            line.info = "/null"
            return line
        if att is not None and att.ignore:
            return line

        ct = (
            cls.get_object_convert_type(type(value), att)
            if convert_type == ConvertType.DEFAULT
            else convert_type
        )
        effective_cnla = (
            att.convert_none_line_attribute
            if (att is not None and att.convert_none_line_attribute is not None)
            else convert_none_line_attribute
        )

        if ct == ConvertType.CLASS:
            target_line_cls = (
                att.iline_type if (att is not None and att.iline_type is not None) else line_cls
            )
            return cls.serialize_object_to_line(
                value,
                name,
                line_cls=target_line_cls,
                force_to_string=True,
                convert_none_line_attribute=effective_cnla,
            )

        if ct == ConvertType.CONVERTER:
            if att is not None and att.converter is not None:
                line.info_display = _invoke_converter(att.converter, value)
            else:
                line.info_display = str(value)
            return line

        if ct == ConvertType.TO_DATETIME:
            line.info_display = str(date_to_ticks(value))
            return line

        if ct == ConvertType.TO_FLOAT:
            fval = value if isinstance(value, FInt64) else FInt64.from_object(value)
            line.info_display = fval.to_store_string()
            return line

        if ct == ConvertType.TO_ENUM:
            line.info_display = value.name if isinstance(value, Enum) else str(value)
            return line

        if ct in (ConvertType.TO_ARRAY, ConvertType.TO_LIST):
            parts = [
                text_replace(
                    cls.get_object_string(
                        item, convert_none_line_attribute=effective_cnla
                    )
                )
                for item in value
            ]
            line.info = ",".join(parts)
            return line

        if ct == ConvertType.TO_DICTIONARY:
            for k, v in value.items():
                sub = line_cls()
                sub.name = cls.get_object_string(k, convert_none_line_attribute=effective_cnla)
                sub.info = (
                    ""
                    if v is None
                    else text_replace(
                        cls.get_object_string(v, convert_none_line_attribute=effective_cnla)
                    )
                )
                line.add_sub(sub)
            return line

        # Primitives
        if isinstance(value, bool):
            line.info = "True" if value else "False"
        elif isinstance(value, float):
            line.info = format_double(value)
        else:
            line.info_display = str(value)
        return line

    @classmethod
    def _field_to_line(
        cls,
        name: str,
        value: Any,
        att: LineAttribute | None,
        *,
        line_cls: type[LineBase] = Line,
        force_to_string: bool | None = None,
        convert_none_line_attribute: bool | None = None,
    ) -> LineBase:
        effective_force = (
            (att.force_to_string if att is not None else False)
            if force_to_string is None
            else force_to_string
        )
        ln = att.name if (att is not None and att.name is not None) else name

        if value is None:
            t = line_cls()
            t.name = ln
            t.info = "/null"
            return t

        ct = cls.get_object_convert_type(type(value), att)
        effective_cnla = (
            att.convert_none_line_attribute
            if (att is not None and att.convert_none_line_attribute is not None)
            else convert_none_line_attribute
        )

        if effective_force or cls.get_object_is_string(ct):
            t = line_cls()
            t.name = ln
            t.info = cls.get_object_string(
                value,
                ct,
                att=att,
                convert_none_line_attribute=effective_cnla,
            )
            return t

        return cls.get_object_line(
            value,
            ln,
            line_cls=line_cls,
            convert_type=ct,
            att=att,
            convert_none_line_attribute=effective_cnla,
        )

    @classmethod
    def serialize_object_to_list(
        cls,
        value: Any,
        *,
        line_cls: type[LineBase] = Line,
        force_to_string: bool | None = None,
        convert_none_line_attribute: bool | None = None,
    ) -> list[LineBase]:
        """Serialize a dataclass, object, list, tuple, or dict into a list of Lines."""
        ct = cls.get_object_convert_type(type(value))
        result: list[LineBase] = []

        if ct == ConvertType.CLASS:
            specs = _resolve_field_specs(type(value), convert_none_line_attribute)
            for field_name, _, att in specs:
                field_val = getattr(value, field_name)
                result.append(
                    cls._field_to_line(
                        field_name,
                        field_val,
                        att,
                        line_cls=line_cls,
                        force_to_string=force_to_string,
                        convert_none_line_attribute=convert_none_line_attribute,
                    )
                )
            return result

        if ct == ConvertType.TO_LIST:
            for item in value:
                result.append(
                    cls.get_object_line(
                        item,
                        "item",
                        line_cls=line_cls,
                        convert_none_line_attribute=convert_none_line_attribute,
                    )
                )
            return result

        if ct == ConvertType.TO_ARRAY:
            for idx, item in enumerate(value):
                result.append(
                    cls.get_object_line(
                        item,
                        str(idx),
                        line_cls=line_cls,
                        convert_none_line_attribute=convert_none_line_attribute,
                    )
                )
            return result

        if ct == ConvertType.TO_DICTIONARY:
            for k, v in value.items():
                key_name = cls.get_object_string(
                    k, convert_none_line_attribute=convert_none_line_attribute
                )
                result.append(
                    cls.get_object_line(
                        v,
                        key_name,
                        line_cls=line_cls,
                        convert_none_line_attribute=convert_none_line_attribute,
                    )
                )
            return result

        raise TypeError("serialize_object_to_list only supports Class, list/tuple, and dict")

    @classmethod
    def serialize_object_to_lps(
        cls,
        value: Any,
        *,
        lps_cls: type[Any] = LpsDocument,
        line_cls: type[LineBase] = Line,
        force_to_string: bool = False,
        convert_none_line_attribute: bool | None = None,
    ) -> Any:
        lines = cls.serialize_object_to_list(
            value,
            line_cls=line_cls,
            force_to_string=force_to_string,
            convert_none_line_attribute=convert_none_line_attribute,
        )
        doc = lps_cls()
        for line in lines:
            doc.add_line(line)
        return doc

    @classmethod
    def serialize_object_to_line(
        cls,
        value: Any,
        line_name: str,
        *,
        line_cls: type[LineBase] = Line,
        force_to_string: bool = True,
        convert_none_line_attribute: bool | None = None,
    ) -> LineBase:
        lines = cls.serialize_object_to_list(
            value,
            line_cls=line_cls,
            force_to_string=force_to_string,
            convert_none_line_attribute=convert_none_line_attribute,
        )
        line = line_cls()
        line.name = line_name
        for item in lines:
            line.add_sub(item)
        return line

    @classmethod
    def serialize_object(
        cls,
        value: Any,
        line_name: str | None = None,
        *,
        force_to_string: bool | None = None,
        convert_none_line_attribute: bool | None = None,
    ) -> LpsDocument | Line:
        """Serialize ``value`` to an :class:`LpsDocument` (or :class:`Line` if ``line_name`` given)."""
        if line_name is not None:
            return cls.serialize_object_to_line(  # type: ignore[return-value]
                value,
                line_name,
                line_cls=Line,
                force_to_string=True if force_to_string is None else force_to_string,
                convert_none_line_attribute=convert_none_line_attribute,
            )
        return cls.serialize_object_to_lps(
            value,
            lps_cls=LpsDocument,
            line_cls=Line,
            force_to_string=False if force_to_string is None else force_to_string,
            convert_none_line_attribute=convert_none_line_attribute,
        )

    # ---- deserialization ----------------------------------------------------

    @classmethod
    def get_string_object(
        cls,
        value: str,
        target_type: Any,
        *,
        convert_type: ConvertType = ConvertType.DEFAULT,
        att: LineAttribute | None = None,
        convert_none_line_attribute: bool | None = None,
    ) -> Any:
        """Convert a storage-escaped string to an instance of ``target_type``."""
        if att is not None and att.ignore:
            return None

        effective_cnla = (
            att.convert_none_line_attribute
            if (att is not None and att.convert_none_line_attribute is not None)
            else convert_none_line_attribute
        )

        tp, _ = _unwrap_annotated(target_type)
        tp, is_optional = _unwrap_optional(tp)

        if value == "/null":
            return None

        origin = get_origin(tp)
        args = get_args(tp)
        ct = (
            cls.get_object_convert_type(tp, att)
            if convert_type == ConvertType.DEFAULT
            else convert_type
        )

        if value == "":
            if tp is str or tp is Any:
                return ""
            if tp is bool:
                return False
            if tp is int:
                return 0
            if tp is float:
                return 0.0
            if tp is datetime:
                return min_date()
            if tp is FInt64:
                return FInt64.Zero
            if ct == ConvertType.TO_LIST:
                return []
            if ct == ConvertType.TO_ARRAY:
                return ()
            if ct == ConvertType.TO_DICTIONARY:
                return {}
            if is_optional:
                return None
            if _is_class_type(tp):
                return _instantiate_empty(tp)
            return None

        if ct == ConvertType.TO_LIST:
            elem_type = args[0] if args else str
            nested_cnla = True if effective_cnla is None else effective_cnla
            return [
                cls.get_string_object(
                    text_dereplace(part),
                    elem_type,
                    convert_none_line_attribute=nested_cnla,
                )
                for part in value.split(",")
            ]

        if ct == ConvertType.TO_ARRAY:
            elem_type = args[0] if args else str
            nested_cnla = True if effective_cnla is None else effective_cnla
            return tuple(
                cls.get_string_object(
                    text_dereplace(part),
                    elem_type,
                    convert_none_line_attribute=nested_cnla,
                )
                for part in value.split(",")
            )

        if ct == ConvertType.TO_DICTIONARY:
            k_type = args[0] if len(args) >= 1 else str
            v_type = args[1] if len(args) >= 2 else str
            nested_cnla = True if effective_cnla is None else effective_cnla
            out_dict: dict[Any, Any] = {}
            for entry in value.replace("/n", "\n").split("\n"):
                if not entry or "=" not in entry:
                    continue
                k_raw, v_raw = entry.split("=", 1)
                k_val = cls.get_string_object(
                    text_dereplace(k_raw), k_type, convert_none_line_attribute=nested_cnla
                )
                if k_val is not None:
                    out_dict[k_val] = cls.get_string_object(
                        text_dereplace(v_raw), v_type, convert_none_line_attribute=nested_cnla
                    )
            return out_dict

        if ct == ConvertType.TO_DATETIME:
            ticks = try_parse_int64(value)
            if ticks is not None:
                return ticks_to_date(ticks)
            return str_to_date(text_dereplace(value))

        if ct == ConvertType.TO_FLOAT:
            return FInt64.parse(value)

        if ct == ConvertType.CONVERTER:
            if att is not None and att.converter is not None:
                return _invoke_converter_back(att.converter, text_dereplace(value))
            return text_dereplace(value)

        if ct == ConvertType.TO_ENUM:
            decoded = text_dereplace(value)
            if isinstance(tp, type) and issubclass(tp, Enum):
                if decoded in tp.__members__:
                    return tp[decoded]
                for member in tp:
                    if str(member.value) == decoded or member.name.lower() == decoded.lower():
                        return member
            return decoded

        if ct == ConvertType.CLASS:
            nested_line = Line(text_dereplace(value))
            return cls._populate_class(
                nested_line,
                tp,
                convert_none_line_attribute=effective_cnla,
            )

        # TO_STRING / primitives
        decoded = text_dereplace(value)
        if tp is str or tp is Any:
            return decoded
        if tp is bool:
            return str_to_bool(decoded)
        if tp is int:
            return str_to_int64(decoded)
        if tp is float:
            return str_to_double(decoded)
        if isinstance(tp, type):
            try:
                return tp(decoded)
            except Exception:
                return decoded
        return decoded

    @classmethod
    def _populate_class(
        cls,
        line: LineBase,
        target_cls: type[Any],
        *,
        convert_none_line_attribute: bool | None = None,
    ) -> Any:
        obj = _instantiate_empty(target_cls)
        specs = _resolve_field_specs(target_cls, convert_none_line_attribute)
        nested_cnla = True if convert_none_line_attribute is None else convert_none_line_attribute

        for field_name, field_type, latt in specs:
            lookup_name = latt.name if (latt is not None and latt.name is not None) else field_name
            ignore_case = latt.ignore_case if latt is not None else False
            sub: Sub | None
            if ignore_case:
                lower = lookup_name.lower()
                sub = next((s for s in line.subs if s.name.lower() == lower), None)
            else:
                sub = line.find(lookup_name)

            if sub is not None:
                val = cls.get_sub_object(
                    sub,
                    field_type,
                    att=latt,
                    convert_none_line_attribute=nested_cnla,
                )
                setattr(obj, field_name, val)
        return obj

    @classmethod
    def get_sub_object(
        cls,
        sub: Sub,
        target_type: Any,
        *,
        convert_type: ConvertType = ConvertType.DEFAULT,
        att: LineAttribute | None = None,
        convert_none_line_attribute: bool | None = None,
    ) -> Any:
        """Convert a ``Sub`` or ``LineBase`` into an instance of ``target_type``."""
        if att is not None and att.ignore:
            return None

        effective_cnla = (
            att.convert_none_line_attribute
            if (att is not None and att.convert_none_line_attribute is not None)
            else convert_none_line_attribute
        )

        tp, _ = _unwrap_annotated(target_type)
        tp, _ = _unwrap_optional(tp)
        args = get_args(tp)
        ct = (
            cls.get_object_convert_type(tp, att)
            if convert_type == ConvertType.DEFAULT
            else convert_type
        )

        if isinstance(sub, LineBase) and len(sub.info) == 0:
            if ct == ConvertType.TO_DICTIONARY:
                k_type = args[0] if len(args) >= 1 else str
                v_type = args[1] if len(args) >= 2 else str
                out_dict: dict[Any, Any] = {}
                for child in sub.subs:
                    k_val = cls.get_string_object(child.name, k_type)
                    if k_val is not None:
                        out_dict[k_val] = cls.get_string_object(child.info, v_type)
                return out_dict

            if ct == ConvertType.CLASS:
                return cls._populate_class(
                    sub,
                    tp,
                    convert_none_line_attribute=effective_cnla,
                )

            if ct == ConvertType.TO_ARRAY:
                elem_type = args[0] if args else str
                nested_cnla = True if effective_cnla is None else effective_cnla
                return tuple(
                    cls.get_sub_object(child, elem_type, convert_none_line_attribute=nested_cnla)
                    for child in sub.subs
                )

            if ct == ConvertType.TO_LIST:
                elem_type = args[0] if args else str
                nested_cnla = True if effective_cnla is None else effective_cnla
                return [
                    cls.get_sub_object(child, elem_type, convert_none_line_attribute=nested_cnla)
                    for child in sub.subs
                ]

        return cls.get_string_object(
            sub.info,
            target_type,
            convert_type=ct,
            att=att,
            convert_none_line_attribute=effective_cnla,
        )

    @classmethod
    def deserialize_object(
        cls,
        source: LPS | LpsDict | LineBase | Sub | Iterable[LineBase] | str,
        target_type: type[T],
        *,
        convert_none_line_attribute: bool | None = None,
    ) -> T:
        """Deserialize an LPS document, Line, Sub, line list, or LPS string into ``target_type``."""
        if isinstance(source, str):
            source = LPS(source)

        if isinstance(source, (LPS, LpsDict)):
            wrapper = Line()
            wrapper.add_range(source.to_list())
            return cls.get_sub_object(
                wrapper,
                target_type,
                convert_none_line_attribute=convert_none_line_attribute,
            )

        if isinstance(source, Sub):
            return cls.get_sub_object(
                source,
                target_type,
                convert_none_line_attribute=convert_none_line_attribute,
            )

        wrapper = Line()
        wrapper.add_range(source)
        return cls.get_sub_object(
            wrapper,
            target_type,
            convert_none_line_attribute=convert_none_line_attribute,
        )

    # ---- C# compatible aliases ----------------------------------------------

    GetObjectConvertType = get_object_convert_type
    GetObjectIsString = get_object_is_string
    GetObjectString = get_object_string
    GetObjectLine = get_object_line
    SerializeObjectToList = serialize_object_to_list
    SerializeObjectToLPS = serialize_object_to_lps
    SerializeObjectToLine = serialize_object_to_line
    SerializeObject = serialize_object
    GetStringObject = get_string_object
    GetSubObject = get_sub_object
    DeserializeObject = deserialize_object


# Ensure typing helper referenced cleanly
_ = (typing, str_to_int)
