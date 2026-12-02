"""Display <-> storage text escaping (Sub.TextReplace / Sub.TextDeReplace)."""

from __future__ import annotations

import re

_REPLACE_TABLE = str.maketrans(
    {
        "|": "/!|",
        "/": "/!",
        "\t": "/tab",
        "\n": "/n",
        "\r": "/r",
        "#": "/id",
        ",": "/com",
    }
)

_DEREPLACE_MAP: dict[str, str] = {
    "/stop": ":|",
    "/equ": "=",
    "/tab": "\t",
    "/n": "\n",
    "/r": "\r",
    "/id": "#",
    "/com": ",",
    "/!|": "|",
    "/!": "/",
    "/|": "|",
}

_DEREPLACE_RE = re.compile(r"/(?:stop|equ|tab|n|r|id|com|!\||!|\|)")


def text_replace(text: str | None) -> str:
    """Convert display text to storage text (escape LPS keywords).

    Equivalent to C# ``Sub.TextReplace`` chained ``String.Replace`` calls:
    ``|`` -> ``/!|``, ``/`` -> ``/!``, ``\\t`` -> ``/tab``, ``\\n`` -> ``/n``,
    ``\\r`` -> ``/r``, ``#`` -> ``/id``, ``,`` -> ``/com``.
    """
    if not text:
        return ""
    return text.translate(_REPLACE_TABLE)


def text_dereplace(text: str | None) -> str:
    """Convert storage text back to display text.

    Equivalent to C# ``Sub.TextDeReplace`` chained ``String.Replace`` calls.
    """
    if not text or "/" not in text:
        return text or ""
    return _DEREPLACE_RE.sub(lambda m: _DEREPLACE_MAP[m.group(0)], text)


# C# compatible aliases
TextReplace = text_replace
TextDeReplace = text_dereplace
