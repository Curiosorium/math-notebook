"""Readable exports (F6).

Two distinct products, as required:
  * ``export_markdown_bundle`` — **readable** Markdown + attachments. Block
    markers are stripped, ink/diagram become SVG previews, images/books are
    copied. Not editable by the workbench (that is the project package).
  * ``export_html`` — a single self-contained HTML page (MathJax via CDN for
    LaTeX rendering).

The *editable* export (full project package) is just a directory copy of the
project layout; see ``ProjectStore``.
"""

from __future__ import annotations

import html as _html
import re
import shutil
from pathlib import Path

from .diagram import Diagram
from .ink import InkDocument
from .model import Block
from .notebook import Notebook
from .storage import ProjectStore


def export_markdown_bundle(
    notebook: Notebook, store: ProjectStore, dest_dir: str | Path
) -> Path:
    """Write a plain-Markdown reading bundle (markers stripped, previews added)."""
    dest = Path(dest_dir)
    assets = dest / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    for b in notebook.document.blocks:
        if b.type == "text":
            lines += [b.body, ""]
        elif b.type == "code":
            lines += [b.body.rstrip("\n"), ""]
        elif b.type == "ink":
            asset = notebook.assets.get(b.id)
            if isinstance(asset, InkDocument):
                name = _write_preview(assets, f"ink-{b.id}.svg", asset.to_svg())
                lines += [f"![手写草稿](assets/{name})", ""]
        elif b.type == "diagram":
            asset = notebook.assets.get(b.id)
            if isinstance(asset, Diagram):
                name = _write_preview(assets, f"diagram-{b.id}.svg", asset.to_svg())
                lines += [f"![图形](assets/{name})", ""]
        elif b.type == "reference":
            lines += [f"> 引用：{b.title or '教材'}（`{b.ref}`）", ""]
            _copy_asset(store, b.ref, assets)
        elif b.type == "image":
            if b.ref and store.asset_exists(b.ref):
                copied = _copy_asset(store, b.ref, assets)
                if copied is not None:
                    lines += [f"![图片](assets/{copied})", ""]
        # unknown blocks: intentionally omitted from the readable export.

    (dest / "notebook.md").write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")
    return dest


def export_html(notebook: Notebook, dest_path: str | Path) -> Path:
    """Write a single self-contained HTML page."""
    parts: list[str] = []
    for b in notebook.document.blocks:
        parts.append(_render_block_html(b, notebook))
    doc = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>math notebook</title>"
        "<script>window.MathJax={tex:{inlineMath:[['$','$'],['\\\\(','\\\\)']]}};</script>"
        "<script src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js' async></script>"
        "<style>body{max-width:46rem;margin:2rem auto;padding:0 1rem;font:17px/1.6 "
        "system-ui,-apple-system,serif;color:#1a1a1a}pre{background:#f5f5f5;padding:.8rem;"
        "overflow:auto;border-radius:6px}code{font-family:ui-monospace,Menlo,monospace}"
        "blockquote{border-left:3px solid #ccc;margin:0;padding-left:1rem;color:#555}"
        ".ink,.diagram{border:1px solid #eee;border-radius:6px;margin:1rem 0}</style></head><body>"
        + "\n".join(parts)
        + "</body></html>"
    )
    p = Path(dest_path)
    p.write_text(doc, encoding="utf-8")
    return p


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _write_preview(assets: Path, name: str, content: str) -> str:
    (assets / name).write_text(content, encoding="utf-8")
    return name


def _copy_asset(store: ProjectStore, rel: str, assets: Path) -> str | None:
    if not rel or not store.asset_exists(rel):
        return None
    name = Path(rel).name
    shutil.copy(store.root / rel, assets / name)
    return name


def _render_block_html(b: Block, notebook: Notebook) -> str:
    if b.type == "text":
        return _markdown_to_html(b.body)
    if b.type == "code":
        code = _strip_fences(b.body)
        return f"<pre><code>{_html.escape(code)}</code></pre>"
    if b.type == "ink":
        asset = notebook.assets.get(b.id)
        if isinstance(asset, InkDocument):
            return f"<div class='ink'>{asset.to_svg()}</div>"
    if b.type == "diagram":
        asset = notebook.assets.get(b.id)
        if isinstance(asset, Diagram):
            return f"<div class='diagram'>{asset.to_svg()}</div>"
    if b.type == "reference":
        return f"<blockquote>引用：{_html.escape(b.title or '教材')}（<code>{_html.escape(b.ref)}</code>）</blockquote>"
    if b.type == "image":
        if b.ref:
            return f"<p><img src='{_html.escape(b.ref)}' alt='图片'/></p>"
    return ""


def _strip_fences(body: str) -> str:
    lines = body.split("\n")
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines)


def _markdown_to_html(text: str) -> str:
    """Minimal, safe Markdown→HTML for the readable export (headings, lists,
    blockquote, code, bold/italic, paragraphs; LaTeX passed through for MathJax)."""
    out: list[str] = []
    in_code = False
    for raw in text.split("\n"):
        line = raw
        if line.strip().startswith("```"):
            if not in_code:
                out.append("<pre><code>")
                in_code = True
            else:
                out.append("</code></pre>")
                in_code = False
            continue
        if in_code:
            out.append(_html.escape(line))
            continue
        stripped = line.strip()
        if not stripped:
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{_inline(m.group(2))}</h{lvl}>")
        elif stripped.startswith("> "):
            out.append(f"<blockquote>{_inline(stripped[2:])}</blockquote>")
        elif re.match(r"^[-*]\s+", line):
            out.append(f"<ul><li>{_inline(re.sub(r'^[-*]\s+', '', line))}</li></ul>")
        else:
            out.append(f"<p>{_inline(line)}</p>")
    if in_code:
        out.append("</code></pre>")
    return "\n".join(out)


def _inline(text: str) -> str:
    # order matters: code, then bold, then italic.
    text = _html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    return text
