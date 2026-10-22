import { expect, it } from "vitest";
import { nearest, resolved, removeObject } from "./diagram";
import type { DiagramObject } from "./types";
const a: DiagramObject = { id: "a", type: "point", x: 10, y: 20 };
const b: DiagramObject = { id: "b", type: "label", x: 100, y: 200, text: "B" };
const edge: DiagramObject = {
  id: "e",
  type: "arrow",
  source: "a",
  target: "b",
  x1: 0,
  y1: 0,
  x2: 0,
  y2: 0,
};
it("follows moved anchors without mutating stored fallback coordinates", () => {
  expect(resolved(edge, [{ ...a, x: 40 }, b, edge])).toMatchObject({
    x1: 40,
    y1: 20,
    x2: 100,
    y2: 200,
  });
  expect(edge.x1).toBe(0);
});
it("snaps only nearby points and labels", () => {
  expect(nearest({ x: 12, y: 21 }, [edge, b, a])?.id).toBe("a");
  expect(nearest({ x: 50, y: 50 }, [a, b, edge])).toBeUndefined();
});
it("deleting an anchor retains the visible edge and its other binding", () => {
  expect(removeObject([a, b, edge], "a")).toEqual([
    b,
    { ...edge, source: undefined, x1: 10, y1: 20, x2: 100, y2: 200 },
  ]);
});
