"""A marimo ``NotebookSerializer`` for the mathnb Markdown format.

marimo's file manager talks to files through a ``NotebookSerializer`` (the
``serialize``/``deserialize``/``extract_header`` protocol), which is a
string<->IR adapter. The mathnb serializer projects only the ``code`` blocks
into marimo's IR — the non-code blocks (text/ink/diagram/reference/image) live
in the authoritative ``notebook.md`` + sidecar store and are *not* representable
in marimo's IR.

That asymmetry shapes both directions:

* ``deserialize`` parses the mathnb Markdown and projects the code blocks to IR
  (the non-code blocks are simply left on disk, untouched).
* ``serialize`` therefore cannot rebuild the document from IR alone. It re-reads
  the authoritative file at ``notebook.filename``, applies the code edits the IR
  carries, and re-encodes the *full* document — so non-code blocks and their
  sidecar refs survive a marimo save unchanged.

Cell identity is the stable ``mb_<block_id>`` name (see
:mod:`mathnb_marimo.projection`); cells whose names do not encode a known block
are appended as new code blocks rather than silently dropped.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from mathnb import Document, make_block
from mathnb.markdown import decode as decode_markdown
from mathnb.markdown import encode as encode_markdown

from .projection import block_id_from_cell_name, to_marimo_ir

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
        """Parse mathnb Markdown and project its code blocks to marimo IR."""
        document = decode_markdown(content)
        return to_marimo_ir(document, filename=filepath)

    def serialize(self, notebook: "NotebookSerializationV1") -> str:
        """Merge the IR's code edits back into the authoritative document.

        Non-code blocks are recovered by re-reading the on-disk file named by
        ``notebook.filename``; when that file is missing or not a mathnb
        notebook, the document is built from the IR alone (all cells become new
        code blocks).
        """
        document = self._load_authority(notebook.filename)
        by_id = {b.id: b for b in document.blocks}

        edits: dict[str, str] = {}
        new_blocks: list = []
        for cell in notebook.cells:
            block_id = block_id_from_cell_name(cell.name)
            block = by_id.get(block_id) if block_id else None
            if block is not None and block.type == "code":
                edits[block_id] = cell.code
            elif block_id:
                # A valid id with no matching block (e.g. the authority was
                # rebuilt from scratch): recreate the block under its encoded id
                # so stable identity survives.
                new_blocks.append(make_block("code", id=block_id, body=cell.code))
            else:
                # A foreign cell name: keep the code under a fresh id.
                new_blocks.append(make_block("code", body=cell.code))

        for block_id, code in edits.items():
            by_id[block_id].body = code

        for block in new_blocks:
            document.append(block)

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
