import { useEffect, useRef, useState } from "react";
import * as pdfjs from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import ePub from "epubjs";
import type { Block } from "./types";
import "pdfjs-dist/web/pdf_viewer.css";

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;
export function Reader({ block, onChange, onQuoteSelected }: { block: Block; onChange: (block: Block) => void; onQuoteSelected?: (quote: string) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const text = useRef<HTMLDivElement>(null);
  const epubView = useRef<HTMLDivElement>(null);
  const rendition = useRef<ReturnType<ReturnType<typeof ePub>["renderTo"]> | null>(null);
  const [pages, setPages] = useState(1);
  const [error, setError] = useState("");
  const [quote, setQuote] = useState(String(block.attrs.quote || ""));
  const page = Number(block.attrs.page || 1);
  const isEpub = block.ref.toLowerCase().endsWith(".epub");
  const latest = useRef({ block, onChange });
  latest.current = { block, onChange };
  useEffect(() => {
    if (!block.ref || isEpub) return;
    let cancelled = false;
    let task: ReturnType<typeof pdfjs.getDocument> | undefined;
    let render: ReturnType<pdfjs.PDFPageProxy["render"]> | undefined;
    let layer: InstanceType<typeof pdfjs.TextLayer> | undefined;
    setError("");
    (async () => {
      task = pdfjs.getDocument({ url: `/api/asset?ref=${encodeURIComponent(block.ref)}` });
      const pdf = await task.promise;
      if (cancelled) return;
      setPages(pdf.numPages);
      const p = await pdf.getPage(Math.max(1, Math.min(page, pdf.numPages)));
      if (cancelled || !canvas.current || !text.current) return;
      const viewport = p.getViewport({ scale: 1.2 });
      canvas.current.width = viewport.width;
      canvas.current.height = viewport.height;
      render = p.render({ canvas: canvas.current, viewport });
      await render.promise;
      if (cancelled) return;
      text.current.replaceChildren();
      text.current.style.setProperty("--scale-factor", "1.2");
      layer = new pdfjs.TextLayer({
        textContentSource: await p.getTextContent(),
        container: text.current,
        viewport,
      });
      await layer.render();
    })().catch((e) => {
      if (!cancelled) setError(String(e));
    });
    return () => {
      cancelled = true;
      render?.cancel();
      layer?.cancel();
      void task?.destroy();
    };
  }, [block.ref, page, isEpub]);
  useEffect(() => {
    if (!block.ref || !isEpub || !epubView.current) return;
    let disposed = false;
    let book: ReturnType<typeof ePub> | undefined;
    setError("");
    (async () => {
      const response = await fetch(`/api/asset?ref=${encodeURIComponent(block.ref)}`);
      if (!response.ok) throw new Error("无法读取 EPUB");
      const buffer = await response.arrayBuffer();
      if (disposed) return;
      book = ePub(buffer);
      const view = book.renderTo(epubView.current!, {
        width: "100%",
        height: 520,
        allowScriptedContent: false,
      });
      rendition.current = view;
      view.on("relocated", (location: { start: { cfi: string } }) => {
        if (disposed) return;
        const { block: b, onChange: change } = latest.current;
        if (b.attrs.cfi !== location.start.cfi)
          change({ ...b, attrs: { ...b.attrs, cfi: location.start.cfi } });
      });
      await view.display(String(latest.current.block.attrs.cfi || "") || undefined);
    })().catch((e) => {
      if (!disposed) setError(String(e));
    });
    return () => {
      disposed = true;
      rendition.current?.destroy();
      rendition.current = null;
      book?.destroy();
    };
  }, [block.ref, isEpub]);
  if (!block.ref) return <p>请先选择 PDF 或 EPUB 教材文件。</p>;
  return (
    <div className="reader">
      <div className="tools">
        {isEpub ? (
          <>
            <button onClick={() => void rendition.current?.prev()}>上一节</button>
            <button onClick={() => void rendition.current?.next()}>下一节</button>
            <span>EPUB 阅读位置会随文档保存</span>
          </>
        ) : (
          <>
            <button
              disabled={page <= 1}
              onClick={() => onChange({ ...block, attrs: { ...block.attrs, page: page - 1 } })}
            >
              上一页
            </button>
            <label>
              页码{" "}
              <input
                aria-label="教材页码"
                type="number"
                min={1}
                max={pages}
                value={page}
                onChange={(e) =>
                  onChange({
                    ...block,
                    attrs: {
                      ...block.attrs,
                      page: Math.min(pages, Math.max(1, Number(e.target.value) || 1)),
                    },
                  })
                }
              />
            </label>
            <span>/ {pages}</span>
            <button
              disabled={page >= pages}
              onClick={() => onChange({ ...block, attrs: { ...block.attrs, page: page + 1 } })}
            >
              下一页
            </button>
          </>
        )}
        <button
          onClick={() => {
            const selection = window.getSelection()?.toString();
            if (selection) { setQuote(selection); onQuoteSelected?.(selection); onChange({ ...block, attrs: { ...block.attrs, quote: selection } }); }
          }}
        >
          引用选中文字
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {isEpub ? (
        <div ref={epubView} className="epub-view" />
      ) : (
        <div className="pdf-page">
          <canvas ref={canvas} />
          <div ref={text} className="textLayer" />
        </div>
      )}
      <label>
        引用摘录
        <textarea
          aria-label="引用摘录"
          value={quote}
          onChange={(e) => setQuote(e.target.value)}
          onBlur={() => onChange({ ...block, attrs: { ...block.attrs, quote } })}
        />
      </label>
      <p>定位：{isEpub ? String(block.attrs.cfi || "首节") : `第 ${page} 页`}</p>
    </div>
  );
}
