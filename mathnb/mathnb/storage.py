"""Sidecar storage: atomic writes, revisions, snapshots, orphan recovery.

Layout (starting point, may be adapted during marimo integration)::

    <root>/
      notebook.md            # authority for text, code content and block order
      assets/
        ink/  diagrams/  images/  books/  other/
      .mathnb/
        project.json         # identity, attachments, settings, revision
        snapshots/           # version snapshots (text authority)
        runtime/             # reserved for runtime state

Guarantees:
  * a save never writes a half file — temp file + fsync + atomic replace;
  * assets are content-addressed (filename = sha256) and written *before* the
    notebook that references them, so a crash leaves recoverable orphans,
    never a body pointing at unwritten data;
  * revisions are checked so an old client cannot silently overwrite a newer
    version.
"""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path
from typing import Optional

from . import markdown
from .ids import new_uuid
from .model import Document
from .schema import Attachment, Project

# Relative subdirectory per attachment kind.
ASSET_DIRS = {
    "ink": "ink",
    "diagram": "diagrams",
    "image": "images",
    "book": "books",
    "other": "other",
}


class RevisionConflict(Exception):
    """Raised when saving with a stale base revision would overwrite newer work."""

    def __init__(self, base: Optional[int], on_disk: int) -> None:
        self.base = base
        self.on_disk = on_disk
        super().__init__(
            f"revision conflict: client base {base!r} != on-disk {on_disk}"
        )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class ProjectStore:
    """Filesystem operations for one notebook project, scoped to ``root``."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    @property
    def notebook_path(self) -> Path:
        return self.root / "notebook.md"

    @property
    def mathnb_path(self) -> Path:
        return self.root / ".mathnb"

    @property
    def project_path(self) -> Path:
        return self.mathnb_path / "project.json"

    @property
    def snapshots_path(self) -> Path:
        return self.mathnb_path / "snapshots"

    # -- lifecycle ----------------------------------------------------------
    def init(self) -> Project:
        """Create a fresh empty project on disk (idempotent)."""
        for sub in ("ink", "diagrams", "images", "books", "other"):
            (self.root / "assets" / sub).mkdir(parents=True, exist_ok=True)
        self.snapshots_path.mkdir(parents=True, exist_ok=True)
        if not self.project_path.exists():
            project = Project(project_id=new_uuid())
            _atomic_write(self.project_path, project.to_json().encode("utf-8"))
            return project
        return self._read_project()

    def load(self) -> tuple[Document, Project]:
        """Load document + project, tolerating a missing notebook (blank doc)."""
        document = (
            markdown.decode(self.notebook_path.read_text(encoding="utf-8"))
            if self.notebook_path.exists()
            else Document()
        )
        project = self._read_project()
        return document, project

    # -- saving -------------------------------------------------------------
    def save(
        self,
        document: Document,
        project: Project,
        *,
        base_revision: Optional[int] = None,
    ) -> Project:
        """Atomically persist the document and bump the revision.

        ``base_revision`` is the revision the caller loaded. If the on-disk
        revision has moved since then, a ``RevisionConflict`` is raised instead
        of silently overwriting newer work.
        """
        self.init()
        on_disk = self._read_project_or_none()
        if base_revision is not None and on_disk is not None and on_disk.revision != base_revision:
            raise RevisionConflict(base_revision, on_disk.revision)

        data = markdown.encode(document).encode("utf-8")
        digest = sha256_bytes(data)

        # Authority text first, then metadata. If we crash between the two, the
        # text is ahead of the revision counter but never half-written; the
        # content hash records exactly what was committed.
        _atomic_write(self.notebook_path, data)
        project.revision = (on_disk.revision if on_disk else 0) + 1
        project.content_hash = digest
        _atomic_write(self.project_path, project.to_json().encode("utf-8"))
        return project

    # -- assets -------------------------------------------------------------
    def save_asset(
        self,
        project: Project,
        kind: str,
        data: bytes,
        *,
        ext: str = ".bin",
        original_name: str = "",
    ) -> tuple[str, str]:
        """Write an immutable, content-addressed asset; return (relpath, sha256)."""
        digest = sha256_bytes(data)
        subdir = ASSET_DIRS.get(kind, "other")
        rel = f"assets/{subdir}/{digest}{ext}"
        abspath = self.root / rel
        if not abspath.exists():
            _atomic_write(abspath, data)
        project.attachments[rel] = Attachment(
            file_id=new_uuid(),
            kind=kind,
            sha256=digest,
            original_name=original_name,
        )
        return rel, digest

    def read_asset(self, rel: str) -> bytes:
        # Guard against path traversal: resolve within root.
        abspath = (self.root / rel).resolve()
        root = self.root.resolve()
        if root != abspath and root not in abspath.parents:
            raise ValueError(f"asset path escapes project root: {rel!r}")
        return abspath.read_bytes()

    def asset_exists(self, rel: str) -> bool:
        return (self.root / rel).exists()

    # -- snapshots & recovery ----------------------------------------------
    def snapshot(self, project: Project) -> Path:
        """Copy the text authority (notebook.md + project.json) into snapshots/."""
        dest = self.snapshots_path / f"r{project.revision:06d}"
        dest.mkdir(parents=True, exist_ok=True)
        if self.notebook_path.exists():
            shutil.copy2(self.notebook_path, dest / "notebook.md")
        shutil.copy2(self.project_path, dest / "project.json")
        return dest

    def list_orphan_assets(self, document: Document) -> list[str]:
        """Return asset files that nothing references (recoverable, not auto-deleted)."""
        referenced: set[str] = set()
        for b in document.blocks:
            if b.ref:
                referenced.add(b.ref)
        assets_dir = self.root / "assets"
        if not assets_dir.exists():
            return []
        orphans = []
        for p in sorted(assets_dir.rglob("*")):
            if p.is_file():
                rel = p.relative_to(self.root).as_posix()
                if rel not in referenced:
                    orphans.append(rel)
        return orphans

    # -- internal -----------------------------------------------------------
    def _read_project_or_none(self) -> Optional[Project]:
        if not self.project_path.exists():
            return None
        return Project.from_json(self.project_path.read_text(encoding="utf-8"))

    def _read_project(self) -> Project:
        return self._read_project_or_none() or Project(project_id=new_uuid())
