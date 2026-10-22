import { describe, it, expect } from "vitest";
import { source, fenced, block } from "./types";
describe("Markdown remains the document authority", () => {
  it.each(["x=1", 'print("```")', 's="````"\ns', ""])("round trips fenced code: %s", (code) => {
    expect(source(fenced(code))).toBe(code);
  });
  it("creates independently typed stable blocks", () => {
    const a = block("text"),
      b = block("ink");
    expect(a.id).toMatch(/^[0-9a-f]{32}$/);
    expect(b.id).not.toBe(a.id);
    expect(a.type).toBe("text");
    expect(a.body).toBe("");
  });
});
