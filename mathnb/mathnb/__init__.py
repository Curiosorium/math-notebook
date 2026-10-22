"""mathnb: core document model and sidecar storage for the math-notebook workbench.

This package is the *authority layer* for a math notebook: the in-memory block
model, the on-disk Markdown + sidecar format, and the atomic save/revision
machinery. It deliberately has no third-party runtime dependencies and no
dependency on marimo, so it can be tested in isolation and later integrated
into marimo's serializer/storage as a clear adapter boundary.
"""

from __future__ import annotations

from .diagram import Diagram
from .ids import coerce_id, is_valid_id, new_id, new_uuid
from .ink import InkDocument, Point, Stroke
from .model import (
    BLOCK_TYPES,
    TEXT_KINDS,
    Block,
    Document,
    SemanticKind,
    make_block,
)
from .notebook import Notebook
from .schema import Attachment, Project
from .storage import ProjectStore

__all__ = [
    "Attachment",
    "BLOCK_TYPES",
    "TEXT_KINDS",
    "Block",
    "Diagram",
    "Document",
    "InkDocument",
    "Notebook",
    "Point",
    "Project",
    "ProjectStore",
    "SemanticKind",
    "Stroke",
    "coerce_id",
    "is_valid_id",
    "make_block",
    "new_id",
    "new_uuid",
]

__version__ = "0.1.0"
