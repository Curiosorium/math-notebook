"""Project-scoped document operations, independent of the Python compute engine."""

from __future__ import annotations

import dataclasses
import fcntl
import hashlib
import io
import json
import math
import re
import threading
import zipfile
from contextlib import contextmanager
from pathlib import Path

from mathnb.diagram import Diagram
from mathnb.ink import InkDocument
from mathnb.markdown import decode
from mathnb.model import Block
from mathnb.schema import Project
from mathnb.storage import ProjectStore

from mathnb import Document, Notebook

from .merge import merge_document
from .service_errors import Conflict

MAX_BYTES = 32 * 1024 * 1024


class DocumentService:
    def __init__(self, root: Path):
        self.store = ProjectStore(root.resolve())
        self.store.init()
        self.lock = threading.RLock()
        self.local = threading.local()

    @contextmanager
    def transaction(self):
        with self.lock:
            if getattr(self.local, "active", False):
                yield
                return
            with (self.store.mathnb_path / "document.lock").open("a") as handle:
                fcntl.flock(handle, fcntl.LOCK_EX)
                self.local.active = True
                try:
                    yield
                finally:
                    self.local.active = False
                    fcntl.flock(handle, fcntl.LOCK_UN)

    def digest(self):
        path = self.store.notebook_path
        return hashlib.sha256(path.read_bytes() if path.exists() else b"").hexdigest()

    def asset_path(self, ref):
        if not isinstance(ref, str) or not ref.startswith("assets/"):
            raise ValueError("Asset must be below assets/")
        path = (self.store.root / ref).resolve()
        assets = (self.store.root / "assets").resolve()
        if self.store.root not in path.parents or assets not in path.parents:
            raise ValueError("Asset escapes the project")
        if not path.is_file():
            raise FileNotFoundError("Asset does not exist")
        return path

    def read(self):
        with self.transaction():
            document, project = self.store.load()
            assets = {}
            for block in document:
                if block.ref:
                    path = self.asset_path(block.ref)
                    if block.type == "ink":
                        assets[block.id] = InkDocument.from_json(
                            path.read_text(encoding="utf-8")
                        ).to_dict()
                    elif block.type == "diagram":
                        assets[block.id] = Diagram.from_json(
                            path.read_text(encoding="utf-8")
                        ).to_dict()
            return {
                "blocks": [dataclasses.asdict(b) for b in document],
                "assets": assets,
                "revision": project.revision,
                "digest": self.digest(),
                "settings": project.settings,
                "project_id": project.project_id,
            }

    def check_base(self, payload):
        _, project = self.store.load()
        if (
            payload.get("revision") != project.revision
            or payload.get("digest") != self.digest()
        ):
            raise Conflict(
                "文档已被其他客户端或外部编辑器修改。请保留本地草稿并重新载入。"
            )
        return project

    def save(self, payload):
        with self.transaction():
            json.dumps(payload, allow_nan=False)
            merged = False
            try:
                project = self.check_base(payload)
            except Conflict:
                current = self.read()
                revision = payload.get("revision")
                if not isinstance(revision, int) or revision >= current["revision"]:
                    raise
                base = self.snapshot_state(revision, payload.get("digest"))
                payload = merge_document(base, payload, current)
                merged = True
                project = self.check_base(payload)
            if not isinstance(payload.get("assets", {}), dict):
                raise TypeError("Invalid asset map")
            raw = payload.get("blocks")
            if not isinstance(raw, list) or len(raw) > 10000:
                raise ValueError("Invalid block list")
            blocks = []
            assets = {}
            existing, _ = self.store.load()
            unknown = {b.id: b for b in existing if b.is_unknown}
            for item in raw:
                if not isinstance(item, dict):
                    raise TypeError("Invalid block")
                block = Block(**item)
                if block.is_unknown and (
                    block.id not in unknown or block != unknown[block.id]
                ):
                    raise ValueError("Unknown block payload must be preserved")
                for field in ("body", "kind", "title", "ref"):
                    if not isinstance(getattr(block, field), str):
                        raise TypeError("Invalid block field")
                if not isinstance(block.attrs, dict):
                    raise TypeError("Invalid block attributes")
                if block.ref:
                    path = self.asset_path(block.ref)
                    if block.ref not in project.attachments:
                        kind = {
                            "reference": "book",
                            "image": "image",
                            "ink": "ink",
                            "diagram": "diagram",
                        }.get(block.type, "other")
                        self.store.save_asset(
                            project,
                            kind,
                            path.read_bytes(),
                            ext=path.suffix,
                            original_name=str(block.attrs.get("filename", "")),
                        )
                value = payload.get("assets", {}).get(block.id)
                if value is not None and block.type in ("ink", "diagram"):
                    if not isinstance(value, dict) or value.get("id") != block.id:
                        raise ValueError("Asset identity does not match its block")
                    self.validate_geometry(value)
                    assets[block.id] = (
                        InkDocument.from_dict(value)
                        if block.type == "ink"
                        else Diagram.from_dict(value)
                    )
                blocks.append(block)
            # Older clients cannot accidentally discard unknown newer-format blocks.
            if not set(unknown) <= {b.id for b in blocks}:
                raise ValueError("Unknown blocks must be retained")
            document = Document(blocks)
            document.validate()
            settings = payload.get("settings", project.settings)
            if not isinstance(settings, dict):
                raise TypeError("Invalid settings")
            project.settings = settings
            notebook = Notebook(document, project, assets)
            if self.store.notebook_path.exists():
                _, previous = self.store.load()
                self.store.snapshot(previous)
            notebook.save(self.store, base_revision=project.revision)
            self.store.snapshot(project)
            result = self.read()
            if merged:
                result["merged"] = True
            return result

    @staticmethod
    def validate_geometry(value):
        # Reject non-finite values before they enter raw assets or SVG renderers.
        def visit(node):
            if isinstance(node, float) and not math.isfinite(node):
                raise ValueError("Non-finite geometry")
            if isinstance(node, dict):
                for v in node.values():
                    visit(v)
            elif isinstance(node, list):
                for v in node:
                    visit(v)

        visit(value)
        if value.get("schema") == "mathnb.ink":
            strokes = value.get("strokes", [])
            if not isinstance(strokes, list):
                raise ValueError("Invalid strokes")
            stroke_ids = [
                stroke.get("id") for stroke in strokes if isinstance(stroke, dict)
            ]
            if len(stroke_ids) != len(set(stroke_ids)):
                raise ValueError("Duplicate stroke identity")
            for stroke in strokes:
                if not isinstance(stroke, dict):
                    raise TypeError("Invalid stroke")
                if not re.fullmatch(
                    r"#[0-9a-fA-F]{6}", str(stroke.get("color", "#000000"))
                ):
                    raise ValueError("Invalid ink color")
                if (
                    not isinstance(stroke.get("width", 2), (int, float))
                    or not 0 < stroke.get("width", 2) <= 100
                ):
                    raise ValueError("Invalid stroke width")
                for point in stroke.get("points", []):
                    if any(
                        not isinstance(point.get(k), (int, float))
                        for k in ("x", "y", "t", "p")
                    ):
                        raise ValueError("Invalid stroke coordinates")
                    if not 0 <= point["p"] <= 1:
                        raise ValueError("Invalid pressure")
        if value.get("schema") == "mathnb.diagram":
            objects = value.get("objects", [])
            if not isinstance(objects, list):
                raise ValueError("Invalid diagram")
            object_ids = [obj.get("id") for obj in objects if isinstance(obj, dict)]
            if len(object_ids) != len(set(object_ids)):
                raise ValueError("Duplicate diagram object identity")
            for obj in objects:
                if not isinstance(obj, dict):
                    raise TypeError("Invalid diagram object")
                if not re.fullmatch(r"[0-9a-f]{32}", str(obj.get("id", ""))):
                    raise ValueError("Invalid object id")
                kind = obj.get("type")
                keys = (
                    ("x", "y")
                    if kind in ("point", "label")
                    else ("x1", "y1", "x2", "y2")
                    if kind in ("line", "arrow")
                    else ()
                )
                if any(not isinstance(obj.get(k), (int, float)) for k in keys):
                    raise ValueError("Invalid diagram coordinates")
                for key in ("r", "width", "size"):
                    if key in obj and (
                        not isinstance(obj[key], (int, float))
                        or not 0 < obj[key] <= 100
                    ):
                        raise ValueError("Invalid diagram dimensions")
                if "color" in obj and not re.fullmatch(
                    r"#[0-9a-fA-F]{6}", str(obj["color"])
                ):
                    raise ValueError("Invalid diagram color")
                if kind == "label" and not isinstance(obj.get("text"), str):
                    raise ValueError("Invalid label")
                if kind == "freehand" and (
                    not isinstance(obj.get("points"), list)
                    or any(
                        not isinstance(p, list)
                        or len(p) != 2
                        or any(not isinstance(n, (int, float)) for n in p)
                        for p in obj["points"]
                    )
                ):
                    raise ValueError("Invalid freehand points")
        if len(json.dumps(value, allow_nan=False)) > 8 * 1024 * 1024:
            raise ValueError("Geometry exceeds limit")

    def upload(self, name, data):
        suffix = Path(name).suffix.lower()
        kinds = {
            ".pdf": "book",
            ".epub": "book",
            ".png": "image",
            ".jpg": "image",
            ".jpeg": "image",
            ".webp": "image",
            ".gif": "image",
        }
        if suffix not in kinds or not data or len(data) > MAX_BYTES:
            raise ValueError(
                "Supported uploads: PDF, EPUB, PNG, JPEG, WebP, GIF (up to 32 MiB)"
            )
        signatures = {
            ".pdf": b"%PDF-",
            ".epub": b"PK",
            ".png": b"\x89PNG\r\n\x1a\n",
            ".jpg": b"\xff\xd8",
            ".jpeg": b"\xff\xd8",
            ".gif": b"GIF",
        }
        if suffix in signatures and not data.startswith(signatures[suffix]):
            raise ValueError("File contents do not match its extension")
        if suffix == ".webp" and not (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
            raise ValueError("Invalid WebP image")
        with self.transaction():
            # Registration is completed by the next document save. Uploads alone
            # do not bump revision or overwrite an open client's project metadata.
            _, project = self.store.load()
            ref, digest = self.store.save_asset(
                project, kinds[suffix], data, ext=suffix, original_name=Path(name).name
            )
            return {"ref": ref, "sha256": digest, "kind": kinds[suffix]}

    def snapshot_state(self, revision, digest):
        if revision < 0 or not isinstance(digest, str):
            raise Conflict("缺少有效的共同版本，不能自动合并。")
        if revision == 0 and digest == hashlib.sha256(b"").hexdigest():
            return {"blocks": [], "assets": {}, "settings": {}}
        directory = self.store.snapshots_path / f"r{revision:06d}"
        path = directory / "notebook.md"
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest
        ):
            raise Conflict("共同版本不可用，请保留草稿并人工合并。")
        document = decode(path.read_text(encoding="utf-8"))
        project = Project.from_json(
            (directory / "project.json").read_text(encoding="utf-8")
        )
        assets = {}
        for block in document:
            if block.ref and block.type in ("ink", "diagram"):
                value = self.asset_path(block.ref).read_text(encoding="utf-8")
                assets[block.id] = json.loads(value)
        return {
            "blocks": [dataclasses.asdict(b) for b in document],
            "assets": assets,
            "settings": project.settings,
        }

    def history(self):
        with self.transaction():
            return [
                p.name
                for p in sorted(self.store.snapshots_path.iterdir(), reverse=True)
                if p.is_dir()
                and re.fullmatch(r"r\d{6,}", p.name)
                and (p / "notebook.md").is_file()
            ]

    def restore(self, payload):
        version = payload.get("version", "")
        if not isinstance(version, str) or not re.fullmatch(r"r\d{6,}", version):
            raise ValueError("Invalid snapshot")
        with self.transaction():
            self.check_base(payload)
            path = self.store.snapshots_path / version / "notebook.md"
            if not path.is_file():
                raise FileNotFoundError("Snapshot missing")
            doc = decode(path.read_text(encoding="utf-8"))
            current = self.read()
            current["blocks"] = [dataclasses.asdict(b) for b in doc]
            current["assets"] = {}  # Snapshot refs point at immutable original assets.
            return self.save(current)

    def archive(self):
        with self.transaction():
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as out:
                for relative in ("notebook.md", ".mathnb/project.json"):
                    path = self.store.root / relative
                    if path.is_file():
                        out.write(path, relative)
                for version in self.history():
                    for filename in ("notebook.md", "project.json"):
                        snapshot = self.store.snapshots_path / version / filename
                        resolved = snapshot.resolve()
                        if self.store.root not in resolved.parents:
                            raise ValueError("Snapshot escapes project root")
                        if snapshot.is_file():
                            out.write(
                                snapshot,
                                snapshot.relative_to(self.store.root).as_posix(),
                            )
                for path in (self.store.root / "assets").rglob("*"):
                    if path.is_file():
                        self.asset_path(path.relative_to(self.store.root).as_posix())
                        out.write(path, path.relative_to(self.store.root).as_posix())
            return data.getvalue()
