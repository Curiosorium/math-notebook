import tempfile
import unittest
from pathlib import Path

from mathnb import Document, Project, make_block
from mathnb.diagram import Diagram, make_arrow
from mathnb.export import export_html, export_markdown_bundle
from mathnb.ink import InkDocument, Point, Stroke
from mathnb.notebook import Notebook
from mathnb.storage import ProjectStore


class TestExport(unittest.TestCase):
    def _notebook(self) -> Notebook:
        doc = Document(
            [
                make_block("text", body="# 标题\n\n正文 $x$。"),
                make_block("code", body="```python\nprint(1)\n```"),
                make_block("ink"),
                make_block("diagram"),
            ]
        )
        ink = InkDocument(id=doc.blocks[2].id, strokes=[Stroke(id="a" * 32, points=[Point(0, 0), Point(1, 1)])])
        diagram = Diagram(id=doc.blocks[3].id, objects=[make_arrow(0, 0, 1, 1)])
        return Notebook(document=doc, project=Project(), assets={doc.blocks[2].id: ink, doc.blocks[3].id: diagram})

    def test_markdown_bundle_is_readable(self):
        nb = self._notebook()
        with tempfile.TemporaryDirectory() as tmp:
            store = ProjectStore(Path(tmp))
            store.init()
            dest = export_markdown_bundle(nb, store, Path(tmp) / "out")
            text = (dest / "notebook.md").read_text(encoding="utf-8")
            # no mathnb markers leak into the readable export
            self.assertNotIn("mathnb:block", text)
            self.assertIn("# 标题", text)
            self.assertIn("```python", text)
            self.assertIn("手写草稿", text)
            self.assertIn("图形", text)
            self.assertTrue((dest / "assets" / f"ink-{nb.document.blocks[2].id}.svg").exists())

    def test_html_export(self):
        nb = self._notebook()
        with tempfile.TemporaryDirectory() as tmp:
            p = export_html(nb, Path(tmp) / "out.html")
            text = p.read_text(encoding="utf-8")
            self.assertIn("<html", text)
            self.assertIn("<svg", text)
            self.assertIn("mathjax", text.lower())


if __name__ == "__main__":
    unittest.main()
