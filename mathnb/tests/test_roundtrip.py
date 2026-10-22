"""P0 acceptance gate: a mixed note survives save -> close -> reopen intact."""

import tempfile
import unittest
from pathlib import Path

from mathnb import Document, Project, make_block
from mathnb.diagram import Diagram, make_arrow
from mathnb.ink import InkDocument, Stroke, Point
from mathnb.notebook import Notebook
from mathnb.storage import ProjectStore


class TestP0Roundtrip(unittest.TestCase):
    def _make_notebook(self) -> Notebook:
        doc = Document(
            [
                make_block("text", body="思路：$\\sum_{k} k$", kind="", title=""),
                make_block(
                    "text",
                    body="**定理** 结论成立。",
                    kind="theorem",
                    title="定理 1",
                ),
                make_block("code", body="```python\nprint(sum(range(10)))\n```"),
                make_block("ink"),  # ref filled on save
                make_block("diagram"),  # ref filled on save
            ]
        )
        ink_block = doc.blocks[3]
        diagram_block = doc.blocks[4]
        ink = InkDocument(
            id=ink_block.id,
            strokes=[Stroke(id="e" * 32, points=[Point(0, 0, 0, 0.8), Point(5, 5, 10, 0.9)])],
        )
        diagram = Diagram(id=diagram_block.id, objects=[make_arrow(0, 0, 1, 1)])
        return Notebook(document=doc, project=Project(), assets={ink_block.id: ink, diagram_block.id: diagram})

    def test_save_close_reopen_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ProjectStore(Path(tmp))
            store.init()
            nb = self._make_notebook()
            nb.save(store)

            # "close" — reload from a fresh store, no in-memory state carried over
            nb2 = Notebook.load(store)

            # block order + text + code preserved
            self.assertEqual([b.type for b in nb2.document.blocks], ["text", "text", "code", "ink", "diagram"])
            self.assertEqual(nb2.document.blocks[2].body, "```python\nprint(sum(range(10)))\n```")
            self.assertEqual(nb2.document.blocks[1].kind, "theorem")

            # ink strokes and diagram objects are real editable data, not images
            ink = nb2.assets[nb2.document.blocks[3].id]
            self.assertIsInstance(ink, InkDocument)
            self.assertEqual(ink.strokes[0].points[1].x, 5.0)
            diagram = nb2.assets[nb2.document.blocks[4].id]
            self.assertEqual(diagram.objects[0].type, "arrow")

            # ids stable across re-save
            ids_before = nb2.document.ids()
            nb2.save(store, base_revision=nb2.project.revision)
            nb3 = Notebook.load(store)
            self.assertEqual(nb3.document.ids(), ids_before)


if __name__ == "__main__":
    unittest.main()
