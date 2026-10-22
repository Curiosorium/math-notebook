"""``.mathnb/project.json`` schema and versioning.

``project.json`` holds project identity, attachment registration, document
settings and save revision. It is *not* the authority for block content or
order — that is ``notebook.md``. Keeping body/order out of this file is a
deliberate decision (see ADR-001) so the two can never contradict each other.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Optional

from .ids import new_uuid
from .util import json_dumps_stable

SCHEMA_VERSION = 1


@dataclasses.dataclass
class Attachment:
    file_id: str
    kind: str  # book | image | ink | diagram | other
    sha256: str
    original_name: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_id": self.file_id,
            "kind": self.kind,
            "sha256": self.sha256,
            "original_name": self.original_name,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Attachment":
        return cls(
            file_id=d["file_id"],
            kind=d["kind"],
            sha256=d["sha256"],
            original_name=d.get("original_name", ""),
        )


@dataclasses.dataclass
class Project:
    schema_version: int = SCHEMA_VERSION
    project_id: str = ""
    notebook: str = "notebook.md"
    settings: dict[str, Any] = dataclasses.field(default_factory=dict)
    macros: dict[str, str] = dataclasses.field(default_factory=dict)
    attachments: dict[str, Attachment] = dataclasses.field(default_factory=dict)
    revision: int = 0
    content_hash: str = ""  # sha256 of notebook.md at the last successful save

    def __post_init__(self) -> None:
        if not self.project_id:
            self.project_id = new_uuid()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "project_id": self.project_id,
            "notebook": self.notebook,
            "settings": self.settings,
            "macros": self.macros,
            "attachments": {k: v.to_dict() for k, v in self.attachments.items()},
            "revision": self.revision,
            "content_hash": self.content_hash,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Project":
        version = d.get("schema_version", SCHEMA_VERSION)
        if version > SCHEMA_VERSION:
            raise ValueError(
                f"project schema version {version} is newer than supported {SCHEMA_VERSION}"
            )
        return cls(
            schema_version=version,
            project_id=d.get("project_id", "") or new_uuid(),
            notebook=d.get("notebook", "notebook.md"),
            settings=dict(d.get("settings", {})),
            macros=dict(d.get("macros", {})),
            attachments={
                k: Attachment.from_dict(v) for k, v in d.get("attachments", {}).items()
            },
            revision=int(d.get("revision", 0)),
            content_hash=d.get("content_hash", ""),
        )

    def to_json(self) -> str:
        return json_dumps_stable(self.to_dict())

    @classmethod
    def from_json(cls, text: str) -> "Project":
        import json

        return cls.from_dict(json.loads(text))
