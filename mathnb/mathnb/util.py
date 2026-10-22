"""Small shared helpers: XML escaping and stable JSON serialization."""

from __future__ import annotations

import json
from typing import Any

_XML_ESCAPES = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&apos;",
}


def escape_xml(text: str) -> str:
    return "".join(_XML_ESCAPES.get(ch, ch) for ch in text)


def json_dumps_stable(obj: Any) -> str:
    """Deterministic JSON: sorted keys, no trailing spaces.

    Used for content-addressing assets so the same logical content always
    produces the same digest regardless of dict insertion order.
    """
    return json.dumps(
        obj,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
