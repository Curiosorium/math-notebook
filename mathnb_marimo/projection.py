"""Project the ``mathnb`` document onto marimo's code-cell IR.

The math document (``mathnb.Document``) is the authority: an ordered list of
blocks of six types (``text`` / ``code`` / ``ink`` / ``diagram`` / ``reference``
/ ``image``), each carrying a stable 32-hex ``id``. marimo only understands
executable cells, so execution is driven by a *projection*: the document's
``code`` blocks are mapped one-to-one onto a marimo ``NotebookSerializationV1``
(a list of ``CellDef``), while the non-code blocks stay in the sidecar store and
are never handed to marimo.

Stability is the point. marimo's serialization IR does not carry a stable cell
id through a Markdown round-trip; the only persistent per-cell identity is the
cell ``name``. This module therefore derives a reversible marimo cell name from
each block id (``mb_<block_id>``) and records the block-id <-> cell-name <-> index
mapping in a :class:`Projection`. Code edits and runtime errors that come back
from marimo are routed to the correct block through this mapping, which also
preserves error location (``document_index``) for diagnostics.

The pure mapping logic below has no marimo import; the IR construction functions
import marimo lazily so this module's mapping layer stays testable in isolation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Optional

from mathnb import Document
from mathnb.ids import is_valid_id

if TYPE_CHECKING:
    from marimo._schemas.serialization import NotebookSerializationV1

# Prefix chosen so that every derived cell name is a valid Python identifier
# (never starts with a digit) and is never one of marimo's internal names
# ("_" / "__"), which marimo would otherwise strip on save.
CELL_NAME_PREFIX = "mb_"


def cell_name_for(block_id: str) -> str:
    """Return the stable marimo cell name for a mathnb block id.

    The mapping is deliberately a pure string transform (prefix + id) so it is
    trivially reversible and does not require a lookup table.
    """
    if not is_valid_id(block_id):
        raise ValueError(f"invalid block id {block_id!r}")
    return f"{CELL_NAME_PREFIX}{block_id}"


def block_id_from_cell_name(cell_name: str) -> Optional[str]:
    """Return the mathnb block id encoded in ``cell_name``, or ``None``.

    ``None`` means the cell name was not produced by this adapter (e.g. a
    hand-authored marimo cell). Callers must treat such cells as unmapped rather
    than guessing.
    """
    if not isinstance(cell_name, str) or not cell_name.startswith(CELL_NAME_PREFIX):
        return None
    block_id = cell_name[len(CELL_NAME_PREFIX) :]
    return block_id if is_valid_id(block_id) else None


@dataclass(frozen=True)
class ProjectionEntry:
    """One code block's position in both the document and the marimo projection."""

    block_id: str
    cell_name: str
    cell_index: int  # position among code blocks (== index into the IR cells)
    document_index: int  # position in the full document, for error location


@dataclass
class Projection:
    """A stable bijection between a document's code blocks and marimo cells."""

    entries: list[ProjectionEntry]

    def entry_for_block(self, block_id: str) -> Optional[ProjectionEntry]:
        for entry in self.entries:
            if entry.block_id == block_id:
                return entry
        return None

    def entry_for_cell_name(self, cell_name: str) -> Optional[ProjectionEntry]:
        block_id = block_id_from_cell_name(cell_name)
        return self.entry_for_block(block_id) if block_id else None

    @property
    def code_block_ids(self) -> list[str]:
        return [entry.block_id for entry in self.entries]

    def __len__(self) -> int:
        return len(self.entries)


def project_document(document: Document) -> Projection:
    """Build the code projection for ``document`` (code blocks only, in order).

    Non-code blocks are skipped but still advance ``document_index``, so each
    entry's ``document_index`` is its true position in the full document.
    """
    entries: list[ProjectionEntry] = []
    cell_index = 0
    for document_index, block in enumerate(document.blocks):
        if block.type != "code":
            continue
        entries.append(
            ProjectionEntry(
                block_id=block.id,
                cell_name=cell_name_for(block.id),
                cell_index=cell_index,
                document_index=document_index,
            )
        )
        cell_index += 1
    return Projection(entries)


def to_marimo_ir(
    document: Document,
    app_options: Optional[dict[str, Any]] = None,
    filename: Optional[str] = None,
) -> "NotebookSerializationV1":
    """Build marimo's code-cell IR from the mathnb document.

    Only ``code`` blocks are projected; every other block type is the
    responsibility of the sidecar store and is absent from the IR. Cell ``name``
    carries the block id so results/edits can be routed back (see
    :func:`code_sources_from_ir`).
    """
    from marimo._schemas.serialization import (
        AppInstantiation,
        CellDef,
        NotebookSerializationV1,
    )

    projection = project_document(document)
    cells: list[CellDef] = []
    for entry in projection.entries:
        block = document.by_id(entry.block_id)
        cells.append(
            CellDef(
                code=block.body,
                name=entry.cell_name,
                options={},
            )
        )
    return NotebookSerializationV1(
        app=AppInstantiation(options=dict(app_options or {})),
        cells=cells,
        filename=filename,
    )


def code_sources_from_ir(
    ir: "NotebookSerializationV1",
    projection: Projection,
) -> dict[str, str]:
    """Extract each code block's source from marimo IR, keyed by block id.

    Cells whose names were not produced by this adapter are ignored (they have
    no mathnb block to map back to). This is the inverse of :func:`to_marimo_ir`
    for the code text, and is the entry point for writing marimo edits back into
    the authoritative document.
    """
    by_cell_name = {entry.cell_name: entry for entry in projection.entries}
    result: dict[str, str] = {}
    for cell in ir.cells:
        entry = by_cell_name.get(cell.name)
        if entry is not None:
            result[entry.block_id] = cell.code
    return result


def apply_code_sources(document: Document, code_by_block_id: dict[str, str]) -> Document:
    """Write edited code back into ``document``'s code blocks, in place.

    Only code blocks are touched; a key that is missing from the document or
    names a non-code block is a programming error and raises ``KeyError`` rather
    than being silently dropped. Returns ``document`` for chaining.
    """
    for block_id, code in code_by_block_id.items():
        block = document.by_id(block_id)
        if block.type != "code":
            raise KeyError(f"block {block_id!r} is not a code block")
        block.body = code
    return document
