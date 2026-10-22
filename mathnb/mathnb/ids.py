"""Stable content identifiers.

A content id is the *identity* of a block, stroke, diagram object or
attachment. It is persisted verbatim and never regenerated on load; moving a
block, switching devices and re-saving must not change ids. Display order is a
separate concern (see ``Document``).
"""

from __future__ import annotations

import re
import secrets
import uuid

# 128 bits as 32 lowercase hex chars — compact enough for Markdown markers.
_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def new_id() -> str:
    """Return a fresh 128-bit content id (32 hex chars)."""
    return secrets.token_hex(16)


def new_uuid() -> str:
    """Return a fresh RFC 4122 uuid string (used for project/attachment ids)."""
    return str(uuid.uuid4())


def is_valid_id(value: str) -> bool:
    return isinstance(value, str) and bool(_ID_RE.match(value))


def coerce_id(value: str) -> str:
    """Validate a persisted id, raising if it is malformed.

    We are strict here because a silently-mangled id would corrupt references
    between the Markdown body and sidecar assets.
    """
    if is_valid_id(value):
        return value
    raise ValueError(f"invalid content id: {value!r}")
