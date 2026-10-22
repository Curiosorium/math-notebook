"""mathnb_marimo: adapter between the ``mathnb`` document and marimo's runtime.

The ``mathnb`` package is the authority layer (block model + sidecar storage)
with no third-party runtime dependencies. This package is the *adapter*: it
projects the math document's code blocks onto marimo's code-cell IR
(``NotebookSerializationV1``) so marimo can execute them, while keeping a
stable block-id <-> cell-name mapping to route results and errors back to the
correct block.

Unlike ``mathnb``, this package depends on marimo. The marimo imports are kept
lazy (inside functions) so the pure mapping logic in
:mod:`mathnb_marimo.projection` remains testable without pulling in marimo's
full runtime.
"""

from __future__ import annotations

from .execution import CellResult, ExecutionResult, execute
from .projection import (
    Projection,
    ProjectionEntry,
    apply_code_sources,
    block_id_from_cell_name,
    cell_name_for,
    code_sources_from_ir,
    project_document,
    parse_cell_name,
    strip_code_fence,
    wrap_code_fence,
    text_cell_code,
    markdown_from_text_cell_code,
    to_marimo_ir,
)
from .serializer import (
    MathNotebookSerializer,
    is_mathnb_markdown,
    is_mathnb_project_path,
    select_serializer,
)

__all__ = [
    "CellResult",
    "ExecutionResult",
    "MathNotebookSerializer",
    "Projection",
    "ProjectionEntry",
    "apply_code_sources",
    "block_id_from_cell_name",
    "cell_name_for",
    "code_sources_from_ir",
    "execute",
    "is_mathnb_markdown",
    "is_mathnb_project_path",
    "project_document",
    "parse_cell_name",
    "strip_code_fence",
    "wrap_code_fence",
    "text_cell_code",
    "markdown_from_text_cell_code",
    "select_serializer",
    "to_marimo_ir",
]

__version__ = "0.1.0"
