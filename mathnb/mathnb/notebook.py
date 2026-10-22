"""A ``Notebook`` facade that ties document + sidecar assets + project together.

This is the P0 "unified save/read" entry point: one object you can save and
reload with everything (text, code, ink strokes, diagram objects) intact. The
marimo integration will call into this at the serializer/storage boundary.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Optional

from .diagram import Diagram
from .ink import InkDocument
from .model import Document
from .schema import Project
from .storage import ProjectStore


@dataclasses.dataclass
class Notebook:
    document: Document
    project: Project
    # block_id -> InkDocument | Diagram | bytes (untyped assets)
    assets: dict[str, Any] = dataclasses.field(default_factory=dict)

    @classmethod
    def load(cls, store: ProjectStore) -> "Notebook":
        document, project = store.load()
        assets: dict[str, Any] = {}
        for b in document.blocks:
            if not b.ref or not store.asset_exists(b.ref):
                continue
            data = store.read_asset(b.ref)
            if b.type == "ink":
                assets[b.id] = InkDocument.from_json(data.decode("utf-8"))
            elif b.type == "diagram":
                assets[b.id] = Diagram.from_json(data.decode("utf-8"))
            else:
                assets[b.id] = data
        return cls(document=document, project=project, assets=assets)

    def save(self, store: ProjectStore, *, base_revision: Optional[int] = None) -> Project:
        """Persist assets first (immutable, content-addressed), then the body.

        Ordering matters: assets land before the notebook that references them,
        so a crash leaves recoverable orphans — never a dangling reference.
        """
        for b in self.document.blocks:
            asset = self.assets.get(b.id)
            if b.type == "ink" and isinstance(asset, InkDocument):
                rel, _ = store.save_asset(
                    self.project, "ink", asset.to_json().encode("utf-8"), ext=".json"
                )
                b.ref = rel
            elif b.type == "diagram" and isinstance(asset, Diagram):
                rel, _ = store.save_asset(
                    self.project, "diagram", asset.to_json().encode("utf-8"), ext=".json"
                )
                b.ref = rel
        return store.save(self.document, self.project, base_revision=base_revision)
