export type BlockType = "text" | "code" | "ink" | "diagram" | "reference" | "image" | "unknown";
export interface Block {
  id: string;
  type: BlockType;
  body: string;
  kind: string;
  title: string;
  ref: string;
  attrs: Record<string, unknown>;
  raw_type: string;
  raw: string[];
}
export interface InkPoint {
  x: number;
  y: number;
  t: number;
  p: number;
}
export interface Stroke {
  id: string;
  points: InkPoint[];
  color: string;
  width: number;
  tool: string;
}
export interface Ink {
  schema: "mathnb.ink";
  version: 1;
  id: string;
  unit: "doc";
  strokes: Stroke[];
}
export interface DiagramObject {
  id: string;
  type: "point" | "line" | "arrow" | "label" | "freehand";
  x?: number;
  y?: number;
  source?: string;
  target?: string;
  x1?: number;
  y1?: number;
  x2?: number;
  y2?: number;
  text?: string;
  latex?: boolean;
  color?: string;
  width?: number;
  points?: number[][];
}
export interface Diagram {
  schema: "mathnb.diagram";
  version: 1;
  id: string;
  objects: DiagramObject[];
}
export interface Project {
  blocks: Block[];
  assets: Record<string, Ink | Diagram>;
  revision: number;
  digest: string;
  settings: Record<string, unknown>;
  project_id: string;
  merged?: boolean;
}
export interface Execution {
  cells: Record<string, { output: string; error: string | null }>;
  stdout: string;
  stderr: string;
  succeeded: boolean;
}
export function id() {
  return crypto.randomUUID().replaceAll("-", "");
}
export function block(type: BlockType): Block {
  return {
    id: id(),
    type,
    body: type === "code" ? "```python\n1 + 1\n```" : "",
    kind: "",
    title: "",
    ref: "",
    attrs: {},
    raw_type: "",
    raw: [],
  };
}
export function source(body: string) {
  const match = /^(`{3,}|~{3,})(?:python|py)?\s*\n([\s\S]*?)\n\1\s*$/.exec(body);
  return match ? match[2] : body;
}
export function fenced(code: string) {
  const runs = [...code.matchAll(/`+/g)].map((m) => m[0].length);
  const fence = "`".repeat(Math.max(3, ...runs.map((n) => n + 1)));
  return `${fence}python\n${code}\n${fence}`;
}
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    `/api/${path}`,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.error || `HTTP ${response.status}`);
  }
  return response.json();
}
