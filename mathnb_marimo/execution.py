"""Execute a mathnb document's code blocks via marimo's runtime.

This is the "compute engine" side of the adapter. The math document is *not*
executed as a whole: only its ``code`` blocks are projected onto marimo's IR
(see :mod:`mathnb_marimo.projection`) and run through marimo's script runner,
which performs a real reactive execution of the cell graph. Outputs and errors
are routed back to the originating block ids via the projection's stable
cell-name mapping, so results can be persisted in the sidecar store without
polluting the authoritative Markdown.

Execution is synchronous and blocking; the caller owns the interpreter context.
"""

from __future__ import annotations

import ast
import re
import traceback
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Optional

from mathnb import Document

from .projection import project_document, strip_code_fence, to_marimo_ir

if TYPE_CHECKING:
    from types import TracebackType

# marimo compiles each cell into a temp module named `__marimo__cell_<id>_`.
# The cell id in that filename is how a runtime traceback is attributed back to
# the failing block.
_CELL_FILE_RE = re.compile(r"__marimo__cell_([^_]+)_")

# Used when the caller provides no filename. Must be a real .md suffix so
# marimo's `MarimoPath` validation accepts it; the projection is markdown-like.
_DEFAULT_FILENAME = "mathnb.md"


@dataclass
class CellResult:
    """The known outcome of executing one code block."""

    block_id: str
    output: Any = None  # unwrapped output value; None means no output / assignment
    error: Optional[BaseException] = None  # set iff this block raised


@dataclass
class ExecutionResult:
    """Outcome of executing a document's code blocks.

    ``cell_results`` contains one entry per block whose outcome is *known*: on
    success that is every code block; on failure only the failing block appears
    (marimo's script runner aborts on the first error and does not expose
    partial outputs), so an absent block means "no information", never "ran and
    returned None".
    """

    cell_results: dict[str, CellResult] = field(default_factory=dict)
    globals: dict[str, Any] = field(default_factory=dict)

    def output_for(self, block_id: str) -> Any:
        result = self.cell_results.get(block_id)
        return result.output if result else None

    def error_for(self, block_id: str) -> Optional[BaseException]:
        result = self.cell_results.get(block_id)
        return result.error if result else None

    @property
    def succeeded(self) -> bool:
        return all(r.error is None for r in self.cell_results.values())

    @property
    def failed_block_id(self) -> Optional[str]:
        for block_id, result in self.cell_results.items():
            if result.error is not None:
                return block_id
        return None


def _failing_cell_id(exc: BaseException) -> Optional[str]:
    """Return the marimo cell id implicated in ``exc``'s traceback, if any.

    Walks the exception chain (traceback, then ``__cause__``) and scans frame
    filenames for marimo's compiled-cell module pattern.
    """
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        tb: Optional[TracebackType] = current.__traceback__
        while tb is not None:
            for frame in traceback.extract_tb(tb):
                match = _CELL_FILE_RE.search(frame.filename)
                if match:
                    return match.group(1)
            tb = tb.tb_next
        current = current.__cause__
    return None


def execute(
    document: Document,
    filename: Optional[str] = None,
    glbls: Optional[dict[str, Any]] = None,
) -> ExecutionResult:
    """Execute the document's code blocks and return per-block results.

    Args:
        document: The authoritative math document.
        filename: Optional path used for error reporting and module context.
        glbls: Optional globals to seed the execution (used for overrides /
            controlled single-execution scenarios).

    Returns:
        An :class:`ExecutionResult` keyed by block id.
    """
    from marimo._ast.app import InternalApp
    from marimo._ast.load import load_notebook_ir
    from marimo._runtime.app.script_runner import AppScriptRunner

    projection = project_document(document)
    if len(projection) == 0:
        return ExecutionResult()

    filename = filename or _DEFAULT_FILENAME

    # marimo's serializer can dereference a missing AST on malformed Python.
    # Report the user's syntax error with its stable block id before projection.
    for block in document.blocks:
        if block.type != "code":
            continue
        try:
            ast.parse(strip_code_fence(block.body), filename=filename)
        except SyntaxError as error:
            return ExecutionResult(
                cell_results={block.id: CellResult(block_id=block.id, error=error)}
            )

    ir = to_marimo_ir(document, filename=filename)
    code_names = {entry.cell_name for entry in projection.entries}
    ir = replace(ir, cells=[cell for cell in ir.cells if cell.name in code_names])
    app = load_notebook_ir(ir, filepath=filename)
    internal = InternalApp(app)

    # marimo assigns a runtime cell id at registration time; map it back to our
    # stable block ids through the cell name the projection wrote.
    name_to_cid = {
        cell.name: cell._cell.cell_id  # type: ignore[attr-defined]
        for cell in internal.cell_manager.cells()
    }
    cid_to_block_id = {
        cid: entry.block_id
        for entry in projection.entries
        for cid in [name_to_cid.get(entry.cell_name)]
        if cid is not None
    }

    runner = AppScriptRunner(internal, filename=filename, glbls=glbls or {})

    try:
        outputs, defs = runner.run()
    except BaseException as exc:  # noqa: BLE001 — attribute, don't swallow
        block_id = cid_to_block_id.get(_failing_cell_id(exc) or "")
        # The exception surfaced by run() is the unwrapped user error (a
        # ZeroDivisionError, NameError, ...), which is what belongs in the
        # result. When attribution fails, record it under a sentinel so it is
        # still surfaced rather than silently dropped.
        return ExecutionResult(
            cell_results={
                (block_id if block_id else _UNATTRIBUTED): CellResult(
                    block_id=block_id or _UNATTRIBUTED,
                    error=exc,
                )
            },
            globals={},
        )

    return ExecutionResult(
        cell_results={
            entry.block_id: CellResult(
                block_id=entry.block_id,
                output=outputs.get(name_to_cid[entry.cell_name]),
            )
            for entry in projection.entries
        },
        globals=defs,
    )


# Sentinel for an error that could not be attributed to any specific block.
_UNATTRIBUTED = "__unattributed__"
