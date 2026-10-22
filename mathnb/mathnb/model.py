"""The math-document block model.

A document is an ordered list of blocks. Each block has a stable ``id``
(identity) and a position in the list (display order); the two are independent.

Block types (first-class):
  - ``text``       Markdown prose, may embed inline LaTeX.
  - ``code``       executable code cell (reuses marimo's runtime).
  - ``ink``        raw handwriting strokes (sidecar asset).
  - ``diagram``    editable vector graphic (sidecar asset).
  - ``reference``  located citation into a PDF/EPUB (sidecar metadata).
  - ``image``      a plain image / attachment (sidecar asset).

Semantic annotation for ``text`` blocks (``kind``) implements
definition/theorem/proof as *annotations*, not a second editor. Numbering is
derived at display time from order + kind; stable references use ids.

Unknown block types are preserved: their raw source lines are kept verbatim so
that a newer client's content is never silently dropped by an older one.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Iterator, Optional

from .ids import coerce_id, new_id

BLOCK_TYPES = ("text", "code", "ink", "diagram", "reference", "image")
UNKNOWN_TYPE = "unknown"

# Kinds usable on ``text`` blocks. Empty string means plain prose.
TEXT_KINDS = (
    "",
    "definition",
    "theorem",
    "lemma",
    "corollary",
    "proposition",
    "example",
    "remark",
    "proof",
)


class SemanticKind:
    """Names for the ``kind`` field on text blocks (convenience constants)."""

    PLAIN = ""
    DEFINITION = "definition"
    THEOREM = "theorem"
    LEMMA = "lemma"
    COROLLARY = "corollary"
    PROPOSITION = "proposition"
    EXAMPLE = "example"
    REMARK = "remark"
    PROOF = "proof"


@dataclasses.dataclass
class Block:
    id: str
    type: str
    body: str = ""  # authoritative for text/code; empty for asset-backed types
    kind: str = ""  # semantic annotation for text blocks (see TEXT_KINDS)
    title: str = ""  # optional numbered title, e.g. "定理 1.2"
    ref: str = ""  # sidecar-relative asset path (ink/diagram/reference/image)
    attrs: dict[str, Any] = dataclasses.field(default_factory=dict)
    # For UNKNOWN_TYPE blocks only: the original marker/body lines, verbatim.
    raw_type: str = ""
    raw: list[str] = dataclasses.field(default_factory=list)

    def __post_init__(self) -> None:
        if self.type != UNKNOWN_TYPE and self.type not in BLOCK_TYPES:
            raise ValueError(f"unknown block type {self.type!r}")
        if self.type != UNKNOWN_TYPE:
            coerce_id(self.id)

    @property
    def is_asset_backed(self) -> bool:
        return self.type in ("ink", "diagram", "reference", "image")

    @property
    def is_unknown(self) -> bool:
        return self.type == UNKNOWN_TYPE

    def clone(self, **overrides: Any) -> "Block":
        data = dataclasses.asdict(self)
        data.update(overrides)
        return Block(**data)


def make_block(type: str, **kwargs: Any) -> Block:
    """Create a new block with a fresh id, applying defaults."""
    kwargs.setdefault("id", new_id())
    return Block(type=type, **kwargs)


class Document:
    """An ordered collection of blocks (the display order).

    Invariants enforced by ``validate``:
      * ids are unique;
      * asset-backed blocks that claim a ``ref`` are consistent (path checked
        by the storage layer, not here).
    """

    def __init__(self, blocks: Optional[list[Block]] = None) -> None:
        self.blocks: list[Block] = list(blocks) if blocks is not None else []

    # -- iteration / lookup -------------------------------------------------
    def __iter__(self) -> Iterator[Block]:
        return iter(self.blocks)

    def __len__(self) -> int:
        return len(self.blocks)

    def by_id(self, block_id: str) -> Block:
        for b in self.blocks:
            if b.id == block_id:
                return b
        raise KeyError(block_id)

    def index_of(self, block_id: str) -> int:
        for i, b in enumerate(self.blocks):
            if b.id == block_id:
                return i
        raise KeyError(block_id)

    def ids(self) -> list[str]:
        return [b.id for b in self.blocks]

    # -- structural operations ---------------------------------------------
    def insert(self, index: int, block: Block) -> None:
        if not (0 <= index <= len(self.blocks)):
            raise IndexError(index)
        self.blocks.insert(index, block)
        self.validate()

    def append(self, block: Block) -> None:
        self.insert(len(self.blocks), block)

    def remove(self, block_id: str) -> Block:
        i = self.index_of(block_id)
        return self.blocks.pop(i)

    def move(self, block_id: str, new_index: int) -> None:
        """Move a block to ``new_index`` *after* removal, keeping its id."""
        block = self.remove(block_id)
        if not (0 <= new_index <= len(self.blocks)):
            raise IndexError(new_index)
        self.blocks.insert(new_index, block)

    def reorder(self, ordered_ids: list[str]) -> None:
        """Reorder the whole document to match ``ordered_ids`` (must be a
        permutation of the current ids)."""
        if set(ordered_ids) != {b.id for b in self.blocks} or len(ordered_ids) != len(self.blocks):
            raise ValueError("reorder requires a permutation of current ids")
        by_id = {b.id: b for b in self.blocks}
        self.blocks = [by_id[i] for i in ordered_ids]

    def validate(self) -> None:
        seen: set[str] = set()
        for b in self.blocks:
            if b.id in seen:
                raise ValueError(f"duplicate block id {b.id!r}")
            seen.add(b.id)
