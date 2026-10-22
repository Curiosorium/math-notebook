"""Editable vector diagram model.

First version supports freehand curves, points, lines/arrows and formula
labels. Objects and their relations are stored (not a screenshot); an SVG
preview is generated for plain-Markdown fallback only.
"""

from __future__ import annotations

from typing import Any, Optional, Sequence

from .ids import coerce_id, new_id
from .util import escape_xml, json_dumps_stable

SCHEMA = "mathnb.diagram"
VERSION = 1

OBJECT_TYPES = ("point", "freehand", "line", "arrow", "label")


class DiagramObject:
    """A single diagram element. ``type`` selects which geometry fields are set."""

    def __init__(self, type: str, id: str, **geo: Any) -> None:
        if type not in OBJECT_TYPES:
            raise ValueError(f"unknown diagram object type {type!r}")
        self.type = type
        self.id = id
        self.geo: dict[str, Any] = dict(geo)

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "type": self.type, **self.geo}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DiagramObject":
        obj = dict(d)
        type_ = obj.pop("type")
        id_ = obj.pop("id")
        return cls(type_, id_, **obj)


class Diagram:
    """An editable diagram inside one diagram block."""

    def __init__(self, id: str, objects: Optional[list[DiagramObject]] = None) -> None:
        self.id = id
        self.objects: list[DiagramObject] = objects if objects is not None else []

    def add(self, obj: DiagramObject) -> None:
        self.objects.append(obj)

    def resolved(self, obj: DiagramObject) -> DiagramObject:
        geo = dict(obj.geo)
        if obj.type in ("line", "arrow"):
            for key, x, y in (("source", "x1", "y1"), ("target", "x2", "y2")):
                anchor = next((o for o in self.objects if o.id == geo.get(key)), None)
                if anchor is not None and anchor.type in ("point", "label"):
                    geo[x], geo[y] = anchor.geo["x"], anchor.geo["y"]
        return DiagramObject(obj.type, obj.id, **geo)

    def validate_bindings(self) -> None:
        anchors = {o.id for o in self.objects if o.type in ("point", "label")}
        for obj in self.objects:
            for key in ("source", "target"):
                if key in obj.geo and (obj.type not in ("line", "arrow") or not isinstance(obj.geo[key], str) or obj.geo[key] not in anchors):
                    raise ValueError("diagram endpoint must reference a point or label")

    def remove(self, obj_id: str) -> Optional[DiagramObject]:
        for i, o in enumerate(self.objects):
            if o.id == obj_id:
                for edge in self.objects:
                    if any(edge.geo.get(key) == obj_id for key in ("source", "target")):
                        edge.geo = self.resolved(edge).geo
                        for key in ("source", "target"):
                            if edge.geo.get(key) == obj_id:
                                del edge.geo[key]
                return self.objects.pop(i)
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "version": VERSION,
            "id": self.id,
            "objects": [o.to_dict() for o in self.objects],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Diagram":
        if d.get("schema") != SCHEMA:
            raise ValueError(f"not a diagram: {d.get('schema')!r}")
        if d.get("version") != VERSION:
            raise ValueError(f"unsupported diagram version: {d.get('version')!r}")
        result = cls(
            id=d["id"],
            objects=[DiagramObject.from_dict(o) for o in d.get("objects", [])],
        )
        result.validate_bindings()
        return result

    def to_json(self) -> str:
        return json_dumps_stable(self.to_dict())

    @classmethod
    def from_json(cls, text: str) -> "Diagram":
        import json

        return cls.from_dict(json.loads(text))

    def to_svg(self, *, scale: float = 1.0) -> str:
        parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 400">']
        parts.append(
            '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
            'markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
            '<path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke"/></marker></defs>'
        )
        for o in self.objects:
            parts.append(_render_object(self.resolved(o)))
        parts.append("</svg>")
        return "".join(parts)


def _render_object(o: DiagramObject) -> str:
    g = o.geo
    color = escape_xml(str(g.get("color", "#000000")))
    width = float(g.get("width", 2.0))
    if o.type == "point":
        x, y = g["x"], g["y"]
        r = float(g.get("r", 3.0))
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'
    if o.type == "freehand":
        pts = g["points"]
        d = "M " + " L ".join(f"{p[0]},{p[1]}" for p in pts)
        return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"/>'
    if o.type in ("line", "arrow"):
        marker = ' marker-end="url(#arrow)"' if o.type == "arrow" else ""
        return (
            f'<line x1="{g["x1"]}" y1="{g["y1"]}" x2="{g["x2"]}" y2="{g["y2"]}" '
            f'stroke="{color}" stroke-width="{width}"{marker}/>'
        )
    if o.type == "label":
        x, y = g["x"], g["y"]
        size = float(g.get("size", 14.0))
        text = escape_xml(str(g.get("text", "")))
        return (
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'font-family="serif">{text}</text>'
        )
    raise ValueError(f"cannot render object type {o.type!r}")


def make_point(x: float, y: float, **kw: Any) -> DiagramObject:
    kw.setdefault("r", 3.0)
    return DiagramObject("point", new_id(), x=x, y=y, **kw)


def make_arrow(x1: float, y1: float, x2: float, y2: float, **kw: Any) -> DiagramObject:
    return DiagramObject("arrow", new_id(), x1=x1, y1=y1, x2=x2, y2=y2, **kw)
