"""Merge marimo's editable text/code transport into authoritative mathnb Markdown.

Only text and code blocks have browser transport cells. Asset and unknown
blocks are recovered from disk on save, preserving sidecar references and
metadata. Stable typed cell names carry block identity; foreign cells become
new code blocks. Markdown remains the document authority, never a Python app.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from mathnb import Document, make_block
from mathnb.markdown import decode as decode_markdown
from mathnb.markdown import encode as encode_markdown

from .projection import (
    markdown_from_text_cell_code,
    parse_cell_name,
    to_marimo_ir,
    wrap_code_fence,
)

if TYPE_CHECKING:
    from marimo._schemas.serialization import NotebookSerializationV1

MATHNB_MARKER = "<!-- mathnb:block "


def is_mathnb_markdown(content: str) -> bool:
    """True iff ``content`` is a mathnb notebook (carries the block marker)."""
    return MATHNB_MARKER in content


def is_mathnb_project_path(path: str | Path) -> bool:
    """True iff ``path`` lives in a mathnb project (has a sibling ``.mathnb``).

    This is the reliable directory-level signal for dispatch: it is independent
    of file contents, so it also works on the save path where marimo does not
    pass ``contents`` to the serializer selector.
    """
    try:
        p = Path(path)
    except TypeError:
        return False
    return (p.parent / ".mathnb" / "project.json").exists()


class MathNotebookSerializer:
    """Serialize/deserialize the mathnb Markdown format at marimo's boundary."""

    def deserialize(
        self, content: str, filepath: Optional[str] = None
    ) -> "NotebookSerializationV1":
        """Parse Markdown into code and disabled text transport cells."""
        document = decode_markdown(content)
        return to_marimo_ir(document, filename=filepath)

    def serialize(self, notebook: "NotebookSerializationV1") -> str:
        """Merge text/code edits and ordering into the authoritative document.

        Asset and unknown blocks are recovered by re-reading the on-disk file named by
        ``notebook.filename``; when that file is missing or not a mathnb
        notebook, the text/code document is rebuilt from typed IR cells.
        """
        document = self._load_authority(notebook.filename)
        by_id = {b.id: b for b in document.blocks}

        projected = []
        seen = set()
        for cell in notebook.cells:
            parsed = parse_cell_name(cell.name)
            block_type, block_id = parsed if parsed else ("code", None)
            if block_type not in ("code", "text"):
                raise ValueError(
                    "asset cells are not editable through the code serializer"
                )
            if block_id in seen:
                raise ValueError(f"duplicate cell identity {block_id}")
            if block_id:
                seen.add(block_id)
            body = (
                markdown_from_text_cell_code(cell.code)
                if block_type == "text"
                else wrap_code_fence(cell.code)
            )
            block = by_id.get(block_id)
            if block is not None:
                if block.type != block_type:
                    raise ValueError(f"cell type changed for block {block_id}")
                block.body = body
            else:
                kwargs = {"id": block_id} if block_id else {}
                block = make_block(block_type, body=body, **kwargs)
            projected.append(block)

        # Replace editable slots in browser order, retaining every sidecar and
        # unknown block at its existing anchor. Missing editable cells are deletions.
        remaining = iter(projected)
        merged = []
        for block in document.blocks:
            if block.type in ("code", "text"):
                replacement = next(remaining, None)
                if replacement is not None:
                    merged.append(replacement)
            else:
                merged.append(block)
        merged.extend(remaining)
        document = Document(merged)
        document.validate()

        return encode_markdown(document)

    def extract_header(self, path: Path) -> Optional[str]:
        """Return the header metadata to preserve across saves.

        mathnb stores document metadata in ``.mathnb/project.json`` (not in
        Markdown frontmatter), so there is no Markdown header to extract.
        """
        return None

    @staticmethod
    def _load_authority(filename: Optional[str]) -> Document:
        if not filename or not os.path.exists(filename):
            return Document()
        content = Path(filename).read_text(encoding="utf-8", errors="replace")
        if not is_mathnb_markdown(content):
            # Not our format; do not reinterpret someone else's file.
            return Document()
        return decode_markdown(content)


def select_serializer(
    path: str | Path, contents: Optional[str] = None
) -> Optional[MathNotebookSerializer]:
    """Return a mathnb serializer for ``path``, else ``None``.

    This is the clean dispatch helper a fork calls from marimo's
    ``get_notebook_serializer`` *before* the extension lookup: route mathnb
    projects to :class:`MathNotebookSerializer`, otherwise fall through to
    marimo's built-in serializers. It is a pure function (no monkeypatching), so
    it stays testable and does not depend on marimo's import graph.
    """
    if contents is not None:
        if is_mathnb_markdown(contents):
            return MathNotebookSerializer()
        return None
    if is_mathnb_project_path(path):
        return MathNotebookSerializer()
    return None
