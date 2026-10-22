"""Lossless round-trip between ``notebook.md`` and the block model.

Wire format
-----------
``notebook.md`` is the authoritative source for text, code content and block
display order. Blocks are annotated with invisible HTML comments so that a
plain Markdown reader still sees readable prose and fenced code:

    <!-- mathnb:block id=<hex> type=text kind=theorem title="定理 1.2" -->

    ...Markdown body, possibly containing inline LaTeX $...$...

    <!-- mathnb:block id=<hex> type=code -->

    ```python
    print(1 + 1)
    ```

Asset-backed blocks (ink/diagram/reference/image) carry a ``ref=`` pointing at
a sidecar file; their body is empty in this codec (preview fallbacks are added
by the export layer, never treated as authoritative).

Guarantees:
  * known blocks round-trip exactly (``decode(encode(doc)) == doc``);
  * unknown block types are preserved verbatim (raw marker + body lines);
  * ids are never regenerated for blocks that already have a marker.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from .ids import coerce_id
from .model import BLOCK_TYPES, UNKNOWN_TYPE, Block, Document, make_block

_MARKER_RE = re.compile(r"^<!--\s*mathnb:block\s+(.*?)\s*-->\s*$")
_SAFE_BARE = re.compile(r"^[A-Za-z0-9_.+/:-]+$")

# Attribute names that map to Block fields, not ``attrs``.
RESERVED = {"id", "type", "kind", "title", "ref"}


# --------------------------------------------------------------------------
# attribute (de)serialization for the marker
# --------------------------------------------------------------------------
def _parse_attrs(text: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    i, n = 0, len(text)
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        j = i
        while j < n and text[j] != "=" and not text[j].isspace():
            j += 1
        key = text[i:j]
        i = j
        while i < n and text[i].isspace():
            i += 1
        val = ""
        if i < n and text[i] == "=":
            i += 1
            while i < n and text[i].isspace():
                i += 1
            if i < n and text[i] == '"':
                i += 1
                buf: list[str] = []
                while i < n and text[i] != '"':
                    if text[i] == "\\" and i + 1 < n:
                        i += 1
                    buf.append(text[i])
                    i += 1
                i += 1  # closing quote
                val = "".join(buf)
            else:
                j = i
                while j < n and not text[j].isspace():
                    j += 1
                val = text[i:j]
                i = j
        attrs[key] = val
    return attrs


def _encode_attrs(attrs: dict[str, Any]) -> str:
    parts: list[str] = []
    for k, v in attrs.items():
        if v is None or v == "":
            continue
        s = str(v)
        if _SAFE_BARE.match(s):
            parts.append(f"{k}={s}")
        else:
            parts.append(f'{k}="{_escape_quote(s)}"')
    return " ".join(parts)


def _escape_quote(s: str) -> str:
    if "\n" in s or "\r" in s:
        raise ValueError("marker attribute values may not contain newlines")
    return s.replace("\\", "\\\\").replace('"', '\\"')


# --------------------------------------------------------------------------
# encode / decode
# --------------------------------------------------------------------------
def encode(document: Document) -> str:
    """Serialize a document to ``notebook.md`` text (trailing newline included)."""
    chunks: list[str] = []
    for b in document.blocks:
        if b.is_unknown:
            chunks.append("\n".join(b.raw))
        else:
            attrs: dict[str, Any] = {"id": b.id, "type": b.type}
            if b.kind:
                attrs["kind"] = b.kind
            if b.title:
                attrs["title"] = b.title
            if b.ref:
                attrs["ref"] = b.ref
            for k, v in b.attrs.items():
                if k not in RESERVED and v not in ("", None):
                    attrs[k] = v
            chunks.append("<!-- mathnb:block " + _encode_attrs(attrs) + " -->")
            if b.body:
                chunks.append(b.body.rstrip("\n"))
        chunks.append("")  # blank separator between blocks
    return "\n".join(chunks).rstrip("\n") + "\n"


def decode(text: str) -> Document:
    """Parse ``notebook.md`` into a ``Document``.

    Leading content before the first marker becomes an implicit plain text
    block (this is what a hand-written Markdown file looks like on first open).
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()

    blocks: list[Block] = []

    def emit(marker_attrs: Optional[dict[str, str]], marker_line: str, body: list[str]) -> None:
        if marker_attrs is None:
            content = "\n".join(body).rstrip("\n")
            if content == "":
                return
            blocks.append(make_block("text", body=content))
            return
        btype = marker_attrs.get("type", "")
        if btype not in BLOCK_TYPES:
            blocks.append(
                Block(
                    type=UNKNOWN_TYPE,
                    id=marker_attrs.get("id", ""),
                    raw_type=btype,
                    raw=[marker_line] + list(body),
                )
            )
            return
        blocks.append(
            Block(
                id=coerce_id(marker_attrs["id"]),
                type=btype,
                body="\n".join(body).rstrip("\n"),
                kind=marker_attrs.get("kind", ""),
                title=marker_attrs.get("title", ""),
                ref=marker_attrs.get("ref", ""),
                attrs={k: v for k, v in marker_attrs.items() if k not in RESERVED},
            )
        )

    body: list[str] = []
    marker_attrs: Optional[dict[str, str]] = None
    marker_line = ""
    saw_marker = False
    for line in lines:
        m = _MARKER_RE.match(line)
        if m:
            if saw_marker or body:
                emit(marker_attrs, marker_line, body)
            marker_attrs = _parse_attrs(m.group(1))
            marker_line = line
            body = []
            saw_marker = True
        else:
            body.append(line)
    if saw_marker or body:
        emit(marker_attrs, marker_line, body)

    return Document(blocks)
