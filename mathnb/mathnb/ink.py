"""Native handwriting (ink) data model.

Design notes
------------
* Strokes are stored as **structured raw data** (points with document
  coordinates, time and pressure). SVG/PNG are preview/export only.
* Coordinates are **stable document coordinates** (floats). Viewport zoom and
  device pixel ratio are display transforms and never stored here, so ink does
  not drift when the window is resized.
* Devices without pressure report a defined fallback (``DEFAULT_PRESSURE``).
"""

from __future__ import annotations

import dataclasses
from typing import Any, Iterable, Optional, Sequence

from .ids import coerce_id, new_id
from .util import escape_xml, json_dumps_stable

SCHEMA = "mathnb.ink"
VERSION = 1
DEFAULT_PRESSURE = 1.0  # explicit fallback for pressure-less pointers


@dataclasses.dataclass
class Point:
    x: float
    y: float
    t: float = 0.0  # milliseconds since stroke start
    p: float = DEFAULT_PRESSURE  # pressure in [0, 1]

    def __post_init__(self) -> None:
        self.x = float(self.x)
        self.y = float(self.y)
        self.t = float(self.t)
        self.p = float(self.p)

    def to_dict(self) -> dict[str, float]:
        return {"x": self.x, "y": self.y, "t": self.t, "p": self.p}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Point":
        return cls(x=d["x"], y=d["y"], t=d.get("t", 0.0), p=d.get("p", DEFAULT_PRESSURE))


@dataclasses.dataclass
class Stroke:
    id: str
    points: list[Point]
    color: str = "#000000"
    width: float = 2.0
    tool: str = "pen"  # pen | highlighter (eraser is handled as a deletion op)

    def __post_init__(self) -> None:
        if not self.points:
            raise ValueError("a stroke must have at least one point")
        coerce_id(self.id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "color": self.color,
            "width": self.width,
            "tool": self.tool,
            "points": [p.to_dict() for p in self.points],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Stroke":
        return cls(
            id=d["id"],
            color=d.get("color", "#000000"),
            width=float(d.get("width", 2.0)),
            tool=d.get("tool", "pen"),
            points=[Point.from_dict(p) for p in d["points"]],
        )


@dataclasses.dataclass
class InkDocument:
    """An ordered collection of strokes inside one ink block."""

    id: str  # matches the owning block id
    strokes: list[Stroke] = dataclasses.field(default_factory=list)

    def add(self, stroke: Stroke) -> None:
        self.strokes.append(stroke)

    def remove(self, stroke_id: str) -> Optional[Stroke]:
        for i, s in enumerate(self.strokes):
            if s.id == stroke_id:
                return self.strokes.pop(i)
        return None

    def stroke(self, stroke_id: str) -> Stroke:
        for s in self.strokes:
            if s.id == stroke_id:
                return s
        raise KeyError(stroke_id)

    def select_strokes(self, lasso: Sequence[tuple[float, float]]) -> list[str]:
        """Return ids of strokes with at least one point inside the lasso polygon."""
        poly = [(float(x), float(y)) for x, y in lasso]
        if len(poly) < 3:
            return []
        return [s.id for s in self.strokes if any(_point_in_polygon(p.x, p.y, poly) for p in s.points)]

    def bounds(self) -> Optional[tuple[float, float, float, float]]:
        if not self.strokes:
            return None
        xs = [p.x for s in self.strokes for p in s.points]
        ys = [p.y for s in self.strokes for p in s.points]
        return (min(xs), min(ys), max(xs), max(ys))

    # -- serialization ------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "version": VERSION,
            "id": self.id,
            "unit": "doc",
            "strokes": [s.to_dict() for s in self.strokes],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "InkDocument":
        if d.get("schema") != SCHEMA:
            raise ValueError(f"not an ink document: {d.get('schema')!r}")
        if d.get("version") != VERSION:
            raise ValueError(f"unsupported ink version: {d.get('version')!r}")
        return cls(
            id=d["id"],
            strokes=[Stroke.from_dict(s) for s in d.get("strokes", [])],
        )

    def to_json(self) -> str:
        return json_dumps_stable(self.to_dict())

    @classmethod
    def from_json(cls, text: str) -> "InkDocument":
        import json

        return cls.from_dict(json.loads(text))

    # -- preview (SVG is a rendered *view*, not the source of truth) --------
    def to_svg(self, *, scale: float = 1.0, padding: float = 8.0) -> str:
        bounds = self.bounds()
        if bounds is None:
            w = h = 0.0
        else:
            x0, y0, x1, y1 = bounds
            w = (x1 - x0) * scale + 2 * padding
            h = (y1 - y0) * scale + 2 * padding
            x0 -= padding / scale
            y0 -= padding / scale

        def tx(v: float) -> float:
            return (v - x0) * scale if bounds is not None else 0.0

        def ty(v: float) -> float:
            return (v - y0) * scale if bounds is not None else 0.0

        parts: list[str] = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.2f} {h:.2f}" width="{w:.2f}" height="{h:.2f}">',
        ]
        for s in self.strokes:
            if not s.points:
                continue
            d = "M " + " L ".join(f"{tx(p.x):.2f},{ty(p.y):.2f}" for p in s.points)
            parts.append(
                f'<path d="{d}" fill="none" stroke="{escape_xml(s.color)}" '
                f'stroke-width="{s.width:.2f}" stroke-linecap="round" stroke-linejoin="round"/>'
            )
        parts.append("</svg>")
        return "".join(parts)


def _point_in_polygon(x: float, y: float, poly: Sequence[tuple[float, float]]) -> bool:
    # Ray-casting (even-odd) point-in-polygon test.
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def new_stroke(points: Iterable[tuple[float, float, float, float]], **kw: Any) -> Stroke:
    return Stroke(id=new_id(), points=[Point(x, y, t, p) for x, y, t, p in points], **kw)
