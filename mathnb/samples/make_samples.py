"""Generate the two acceptance sample notebooks (A: computation, B: topology).

Run from anywhere:  python3 samples/make_samples.py
Output goes to  samples/sample_a/  and  samples/sample_b/  (fresh, sidecar layout).

The samples contain no private data; the PDF is a synthetic single-page
placeholder.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mathnb import Diagram, Document, InkDocument, Notebook, Point, Project, ProjectStore, Stroke, make_block
from mathnb.diagram import DiagramObject, make_arrow, make_point

HERE = Path(__file__).resolve().parent


def _minimal_pdf() -> bytes:
    """A small but valid single-page PDF (placeholder textbook)."""
    s = b"BT /F1 18 Tf 72 720 Td (Sample textbook page - placeholder, no private data) Tj ET"
    objs = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>"),
        (4, b"<< /Length " + str(len(s)).encode() + b" >>\nstream\n" + s + b"\nendstream"),
        (5, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: dict[int, int] = {}
    for num, body in objs:
        offsets[num] = len(out)
        out += f"{num} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for num, _ in objs:
        out += f"{offsets[num]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _demo_ink(block_id: str) -> InkDocument:
    return InkDocument(
        id=block_id,
        strokes=[
            Stroke(id="0" * 31 + "1", points=[Point(0, 0, 0, 0.7), Point(20, -10, 8, 0.8), Point(40, 0, 16, 0.9)], color="#1a1a1a", width=2.5),
            Stroke(id="0" * 31 + "2", points=[Point(0, 20, 0, 0.6), Point(15, 25, 9, 0.7), Point(30, 20, 18, 0.8)], color="#1a1a1a", width=2.0),
        ],
    )


def sample_a() -> None:
    doc = Document(
        [
            make_block(
                "text",
                body="## 求小于 1000 的正整数中 3 或 5 的倍数之和\n\n设 $A$ 为 3 的倍数集合，$B$ 为 5 的倍数集合。\n所求为 $|A \\cup B|$，注意 $|A \\cap B|$ 是 15 的倍数。",
            ),
            make_block("ink"),  # editable draft area
            make_block(
                "code",
                body="```python\ns = sum(n for n in range(1000) if n % 3 == 0 or n % 5 == 0)\ns\n```",
            ),
        ]
    )
    ink_block = doc.blocks[1]
    nb = Notebook(document=doc, project=Project(), assets={ink_block.id: _demo_ink(ink_block.id)})
    root = HERE / "sample_a"
    if root.exists():
        shutil.rmtree(root)
    store = ProjectStore(root)
    store.init()
    nb.save(store)
    print(f"sample_a written to {root}")


def sample_b() -> None:
    doc = Document(
        [
            make_block(
                "text",
                body=(
                    "## 带方向的填充三角形\n\n"
                    "以 $[v_0,v_1,v_2]$ 为例，边界算子给出\n\n"
                    "$$\\partial[v_0,v_1,v_2] = [v_1,v_2] - [v_0,v_2] + [v_0,v_1].$$"
                ),
            ),
            make_block("diagram"),  # triangle with directed edges
            make_block("ink"),  # continuation of the proof
            make_block(
                "code",
                body=(
                    "```python\n"
                    "from sympy import Matrix\n\n"
                    "D1 = Matrix([[-1, -1, 0], [1, 0, -1], [0, 1, 1]])\n"
                    "D2 = Matrix([[1], [-1], [1]])\n"
                    "D1 * D2  # 3×1 零矩阵\n"
                    "```"
                ),
            ),
            make_block("reference", title="教材第 1 页"),  # PDF page citation
        ]
    )
    diagram_block = doc.blocks[1]
    ink_block = doc.blocks[2]

    diagram = Diagram(id=diagram_block.id)
    diagram.add(DiagramObject("label", "a" * 31 + "0", x=120, y=310, text="v_0", size=16))
    diagram.add(DiagramObject("label", "a" * 31 + "1", x=330, y=310, text="v_1", size=16))
    diagram.add(DiagramObject("label", "a" * 31 + "2", x=225, y=80, text="v_2", size=16))
    diagram.add(make_arrow(150, 300, 320, 300, color="#000000", width=2.0))
    diagram.add(make_arrow(320, 290, 235, 95, color="#000000", width=2.0))
    diagram.add(make_arrow(215, 95, 135, 295, color="#000000", width=2.0))

    nb = Notebook(
        document=doc,
        project=Project(),
        assets={ink_block.id: _demo_ink(ink_block.id), diagram_block.id: diagram},
    )
    root = HERE / "sample_b"
    if root.exists():
        shutil.rmtree(root)
    store = ProjectStore(root)
    store.init()

    # Register the placeholder book asset and point the reference block at it.
    book_rel, _ = store.save_asset(nb.project, "book", _minimal_pdf(), ext=".pdf", original_name="sample-textbook.pdf")
    ref_block = doc.blocks[4]
    ref_block.ref = book_rel

    nb.save(store)
    print(f"sample_b written to {root}")


if __name__ == "__main__":
    sample_a()
    sample_b()
    # Verify both load back.
    for name in ("sample_a", "sample_b"):
        nb = Notebook.load(ProjectStore(HERE / name))
        types = [b.type for b in nb.document.blocks]
        print(f"{name}: {len(nb.document.blocks)} blocks {types}, assets={sorted(nb.assets)}")
