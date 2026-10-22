import { useRef, useState } from "react";
import type { PointerEvent } from "react";
import { id, type Diagram, type DiagramObject } from "./types";
import { resolved, nearest, removeObject } from "./diagram";
import Markdown from "react-markdown";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
export function DiagramEditor({
  value,
  onChange,
}: {
  value: Diagram;
  onChange: (value: Diagram) => void;
}) {
  const [tool, setTool] = useState<
    "select" | "point" | "line" | "arrow" | "label" | "math" | "freehand"
  >("select");
  const freehand = useRef<DiagramObject | null>(null);
  const [preview, setPreview] = useState<DiagramObject | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [label, setLabel] = useState("A");
  const [origin, setOrigin] = useState<{ x: number; y: number } | null>(null);
  const dragging = useRef<{ id: string; x: number; y: number; object: DiagramObject } | null>(null);
  function pos(e: PointerEvent<SVGSVGElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    return { x: ((e.clientX - r.left) * 600) / r.width, y: ((e.clientY - r.top) * 400) / r.height };
  }
  function down(e: PointerEvent<SVGSVGElement>) {
    if (e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    const p = pos(e);
    if (tool === "point" || tool === "label" || tool === "math") {
      onChange({
        ...value,
        objects: [
          ...value.objects,
          {
            id: id(),
            type: tool === "point" ? "point" : "label",
            ...p,
            ...(tool !== "point" ? { text: label, latex: tool === "math" } : {}),
          },
        ],
      });
      return;
    }
    if (tool === "line" || tool === "arrow") setOrigin(p);
    if (tool === "freehand") {
      freehand.current = { id: id(), type: "freehand", points: [[p.x, p.y]] };
      setPreview(freehand.current);
    }
  }
  function up(e: PointerEvent<SVGSVGElement>) {
    if (e.currentTarget.hasPointerCapture(e.pointerId))
      e.currentTarget.releasePointerCapture(e.pointerId);
    if (origin) {
      const p = pos(e);
      onChange({
        ...value,
        objects: [
          ...value.objects,
          {
            id: id(),
            type: tool === "line" ? "line" : "arrow",
            source: nearest(origin, value.objects)?.id,
            target: nearest(p, value.objects)?.id,
            x1: origin.x,
            y1: origin.y,
            x2: p.x,
            y2: p.y,
          },
        ],
      });
      setOrigin(null);
    }
    if (freehand.current) {
      onChange({ ...value, objects: [...value.objects, freehand.current] });
      freehand.current = null;
      setPreview(null);
    }
    dragging.current = null;
  }
  function move(e: PointerEvent<SVGSVGElement>) {
    const p = pos(e);
    if (freehand.current) {
      freehand.current = { ...freehand.current, points: [...freehand.current.points!, [p.x, p.y]] };
      setPreview(freehand.current);
      return;
    }
    const d = dragging.current;
    if (!d) return;
    const dx = p.x - d.x,
      dy = p.y - d.y;
    const o = d.object;
    const geometry =
      o.type === "line" || o.type === "arrow"
        ? {
            source: undefined,
            target: undefined,
            x1: o.x1! + dx,
            y1: o.y1! + dy,
            x2: o.x2! + dx,
            y2: o.y2! + dy,
          }
        : o.type === "freehand"
          ? { points: o.points!.map(([x, y]) => [x + dx, y + dy]) }
          : { x: o.x! + dx, y: o.y! + dy };
    onChange({
      ...value,
      objects: value.objects.map((v) => (v.id === d.id ? { ...o, ...geometry } : v)),
    });
  }
  function shape(object: DiagramObject) {
    const o = resolved(object, value.objects);
    const props = { stroke: o.color || "#202a42", strokeWidth: o.width || 2 };
    if (o.type === "point") return <circle cx={o.x} cy={o.y} r={5} fill={o.color || "#202a42"} />;
    if (o.type === "label" && o.latex)
      return (
        <foreignObject x={o.x} y={(o.y || 0) - 24} width={250} height={80}>
          <div className="formula-label">
            <Markdown
              remarkPlugins={[remarkMath]}
              rehypePlugins={[rehypeKatex]}
            >{`$${o.text}$`}</Markdown>
          </div>
        </foreignObject>
      );
    if (o.type === "label")
      return (
        <text x={o.x} y={o.y} fontSize={22}>
          {o.text}
        </text>
      );
    if (o.type === "freehand")
      return (
        <polyline {...props} points={o.points?.map((p) => p.join(",")).join(" ")} fill="none" />
      );
    return (
      <line
        {...props}
        x1={o.x1}
        y1={o.y1}
        x2={o.x2}
        y2={o.y2}
        markerEnd={o.type === "arrow" ? `url(#arrow-${value.id})` : undefined}
      />
    );
  }
  return (
    <div>
      <div className="tools">
        {(["select", "point", "line", "arrow", "label", "math", "freehand"] as const).map(
          (t, i) => (
            <button key={t} aria-pressed={tool === t} onClick={() => setTool(t)}>
              {["选择/移动", "点", "线", "箭头", "标签", "公式", "自由曲线"][i]}
            </button>
          ),
        )}
        <input aria-label="图形标签" value={label} onChange={(e) => setLabel(e.target.value)} />
        <button
          disabled={!value.objects.some((o) => o.id === selected && o.type === "label")}
          onClick={() =>
            onChange({
              ...value,
              objects: value.objects.map((o) => (o.id === selected ? { ...o, text: label } : o)),
            })
          }
        >
          更新所选标签
        </button>
        <button
          disabled={!selected}
          onClick={() => {
            onChange({ ...value, objects: removeObject(value.objects, selected!) });
            setSelected(null);
          }}
        >
          删除图形对象
        </button>
      </div>
      <svg
        role="img"
        aria-label="图形画布"
        className="drawing"
        viewBox="0 0 600 400"
        onPointerDown={down}
        onPointerMove={move}
        onPointerUp={up}
        onPointerCancel={() => {
          dragging.current = null;
          freehand.current = null;
          setPreview(null);
          setOrigin(null);
        }}
      >
        <defs>
          <marker
            id={`arrow-${value.id}`}
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="7"
            markerHeight="7"
            orient="auto-start-reverse"
          >
            <path d="M0 0 L10 5 L0 10Z" fill="#202a42" />
          </marker>
        </defs>
        {preview && shape(preview)}
        {value.objects.map((o) => (
          <g
            key={o.id}
            data-object-id={o.id}
            className={selected === o.id ? "selected-object" : ""}
            onPointerDown={(e) => {
              if (tool !== "select") return;
              e.stopPropagation();
              setSelected(o.id);
              if (o.type === "label") setLabel(o.text || "");
              const svg = e.currentTarget.ownerSVGElement!;
              svg.setPointerCapture(e.pointerId);
              const r = svg.getBoundingClientRect();
              dragging.current = {
                id: o.id,
                x: ((e.clientX - r.left) * 600) / r.width,
                y: ((e.clientY - r.top) * 400) / r.height,
                object: structuredClone(resolved(o, value.objects)),
              };
            }}
          >
            {shape(o)}
          </g>
        ))}
      </svg>
      <small>
        箭头端点靠近点或标签时自动绑定，移动节点后连线跟随。拖动整条线可解除绑定；选中标签后可修改文字。
      </small>
    </div>
  );
}
