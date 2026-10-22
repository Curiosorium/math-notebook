import { useRef, useState } from "react";
import type { PointerEvent } from "react";
import { getStroke } from "perfect-freehand";
import { id, type Ink, type InkPoint, type Stroke } from "./types";

function outline(stroke: Stroke) {
  const points = getStroke(
    stroke.points.map((p) => [p.x, p.y, p.p]),
    { size: stroke.width * 3, simulatePressure: false },
  );
  if (!points.length) return "";
  return `M ${points.map((p) => p.join(",")).join(" L ")} Z`;
}
export function InkEditor({ value, onChange }: { value: Ink; onChange: (value: Ink) => void }) {
  const [tool, setTool] = useState<"pen" | "eraser" | "lasso">("pen");
  const [color, setColor] = useState("#202a42");
  const [selection, setSelection] = useState<string[]>([]);
  const [lasso, setLasso] = useState<number[][]>([]);
  const [draft, setDraft] = useState<Stroke | null>(null);
  const active = useRef<Stroke | null>(null);
  const polygon = useRef<number[][]>([]);
  const start = useRef(0);
  const point = (e: PointerEvent<SVGSVGElement>): InkPoint => {
    const r = e.currentTarget.getBoundingClientRect();
    return {
      x: ((e.clientX - r.left) * 600) / r.width,
      y: ((e.clientY - r.top) * 300) / r.height,
      t: performance.now() - start.current,
      p: e.pointerType === "pen" && e.pressure > 0 ? e.pressure : 1,
    };
  };
  function down(e: PointerEvent<SVGSVGElement>) {
    if (e.button !== 0) return;
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    start.current = performance.now();
    const p = point(e);
    if (tool === "lasso") {
      polygon.current = [[p.x, p.y]];
      setLasso(polygon.current);
      return;
    }
    if (tool === "eraser") return;
    active.current = { id: id(), points: [p], color, width: 2, tool: "pen" };
    setDraft(active.current);
  }
  function move(e: PointerEvent<SVGSVGElement>) {
    if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
    const p = point(e);
    if (tool === "lasso") {
      polygon.current = [...polygon.current, [p.x, p.y]];
      setLasso(polygon.current);
      return;
    }
    if (active.current) {
      active.current = { ...active.current, points: [...active.current.points, p] };
      setDraft(active.current);
    }
  }
  function up(e: PointerEvent<SVGSVGElement>) {
    if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
    e.currentTarget.releasePointerCapture(e.pointerId);
    if (tool === "lasso") {
      const poly = polygon.current;
      function inside(x: number, y: number) {
        let result = false;
        for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
          const [xi, yi] = poly[i],
            [xj, yj] = poly[j];
          if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) result = !result;
        }
        return result;
      }
      setSelection(
        value.strokes.filter((s) => s.points.some((p) => inside(p.x, p.y))).map((s) => s.id),
      );
      setLasso([]);
      polygon.current = [];
      return;
    }
    if (active.current) {
      onChange({ ...value, strokes: [...value.strokes, active.current] });
      active.current = null;
      setDraft(null);
    }
  }
  return (
    <div className="ink-editor">
      <div className="tools" aria-label="手写工具">
        <button aria-pressed={tool === "pen"} onClick={() => setTool("pen")}>
          笔
        </button>
        <button aria-pressed={tool === "eraser"} onClick={() => setTool("eraser")}>
          整笔擦除
        </button>
        <button aria-pressed={tool === "lasso"} onClick={() => setTool("lasso")}>
          套索
        </button>
        <button
          disabled={!selection.length}
          onClick={() => {
            onChange({ ...value, strokes: value.strokes.filter((s) => !selection.includes(s.id)) });
            setSelection([]);
          }}
        >
          删除选中笔迹
        </button>
        <button
          disabled={!value.strokes.length}
          onClick={() => onChange({ ...value, strokes: value.strokes.slice(0, -1) })}
        >
          撤销末笔
        </button>
        <input
          aria-label="笔迹颜色"
          type="color"
          value={color}
          onChange={(e) => setColor(e.target.value)}
        />
        <span>{value.strokes.length} 笔</span>
      </div>
      <svg
        role="img"
        aria-label="手写画布"
        viewBox="0 0 600 300"
        className="drawing"
        onPointerDown={down}
        onPointerMove={move}
        onPointerUp={up}
        onPointerCancel={() => {
          active.current = null;
          setDraft(null);
          setLasso([]);
        }}
      >
        {value.strokes.map((s) => (
          <path
            key={s.id}
            data-stroke-id={s.id}
            d={outline(s)}
            fill={s.color}
            opacity={selection.includes(s.id) ? 0.4 : 1}
            onPointerDown={(e) => {
              if (tool === "eraser") {
                e.stopPropagation();
                onChange({ ...value, strokes: value.strokes.filter((x) => x.id !== s.id) });
              }
            }}
          />
        ))}
        {draft && <path d={outline(draft)} fill={draft.color} />}{" "}
        {lasso.length > 1 && (
          <polyline
            points={lasso.map((p) => p.join(",")).join(" ")}
            fill="none"
            stroke="#356ae6"
            strokeDasharray="5 4"
          />
        )}
      </svg>
      <small>原始坐标、时间和压感单独保存；SVG 只是预览。</small>
    </div>
  );
}
