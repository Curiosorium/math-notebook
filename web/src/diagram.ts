import type { DiagramObject } from "./types";

export function resolved(o: DiagramObject, objects: DiagramObject[]): DiagramObject {
  const result = { ...o };
  for (const [key, x, y] of [
    ["source", "x1", "y1"],
    ["target", "x2", "y2"],
  ] as const) {
    const anchor = objects.find(
      (a) => a.id === o[key] && (a.type === "point" || a.type === "label"),
    );
    if (anchor) {
      result[x] = anchor.x;
      result[y] = anchor.y;
    }
  }
  return result;
}
export function nearest(p: { x: number; y: number }, objects: DiagramObject[]) {
  return objects
    .filter((o) => o.type === "point" || o.type === "label")
    .map((o) => ({ o, distance: Math.hypot(o.x! - p.x, o.y! - p.y) }))
    .filter((a) => a.distance <= 20)
    .sort((a, b) => a.distance - b.distance)[0]?.o;
}
export function removeObject(objects: DiagramObject[], id: string): DiagramObject[] {
  return objects
    .filter((o) => o.id !== id)
    .map((o) => {
      if (o.source !== id && o.target !== id) return o;
      const result = resolved(o, objects);
      if (result.source === id) delete result.source;
      if (result.target === id) delete result.target;
      return result;
    });
}
