"""Cursor-capable LPS document (``LpsDocument`` extends ``LPS``)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import overload

from .line import Line
from .line_base import LineBase
from .lps import LPS
from .sub import Sub


class LpsDocument(LPS):
    """LPS document with cursor reading and insertion operations."""

    _line_node: int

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
        self._line_node = 0
        super().__init__(lps_or_line, *more_lines)  # type: ignore[arg-type]

    @property
    def line_node(self) -> int:
        return self._line_node

    @line_node.setter
    def line_node(self, value: int) -> None:
        if value > len(self.assemblage):
            self._line_node = len(self.assemblage)
        elif value < 0:
            self._line_node = 0
        else:
            self._line_node = value

    def read_next(self) -> LineBase | None:
        """Read the line at the cursor and advance the cursor by 1."""
        if self._line_node >= len(self.assemblage):
            return None
        line = self.assemblage[self._line_node]
        self._line_node += 1
        return line

    def read(self) -> LineBase | None:
        """Read the line at the cursor without advancing it."""
        if self._line_node >= len(self.assemblage):
            return None
        return self.assemblage[self._line_node]

    @overload
    def append(self, new_line_or_name: LineBase) -> None: ...
    @overload
    def append(
        self,
        new_line_or_name: str,
        info: str = "",
        text: str = "",
        *subs: Sub,
    ) -> None: ...

    def append(
        self,
        new_line_or_name: LineBase | str,
        info: str = "",
        text: str = "",
        *subs: Sub,
    ) -> None:
        """Insert a line immediately after the current cursor position."""
        if isinstance(new_line_or_name, str):
            line = Line()
            line.load(new_line_or_name, info, text, subs)
            self.insert_line(self._line_node + 1, line)
        else:
            self.insert_line(self._line_node + 1, new_line_or_name)

    def append_sub(self, *new_subs: Sub) -> None:
        """Add one or more subs to the line at the current cursor."""
        current = self.read()
        if current is not None:
            current.add_range(new_subs)

    def append_sub_by_name(self, new_sub_name: str, sub_info: str = "") -> None:
        """Create and add a sub by ``(name, display_info)`` to the line at the cursor."""
        current = self.read()
        if current is not None:
            sub = Sub()
            sub.load(new_sub_name, sub_info)
            current.add_sub(sub)

    def read_reset(self) -> None:
        """Reset cursor to index 0."""
        self._line_node = 0

    def read_end(self) -> None:
        """Move cursor to the end (past the last line)."""
        self._line_node = len(self.assemblage)

    def read_can_next(self) -> bool:
        """Return ``True`` if there is a line at or after the cursor."""
        return self._line_node < len(self.assemblage)

    # ---- C# compatible aliases ----------------------------------------------

    @property
    def LineNode(self) -> int:
        return self.line_node

    @LineNode.setter
    def LineNode(self, value: int) -> None:
        self.line_node = value

    ReadNext = read_next
    Read = read
    Append = append
    AppendSub = append_sub
    ReadReset = read_reset
    ReadEnd = read_end
    ReadCanNext = read_can_next
