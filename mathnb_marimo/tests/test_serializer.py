"""Tests for the mathnb Markdown serializer at marimo's file boundary."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from mathnb import Document, make_block
from mathnb.markdown import encode as encode_markdown

from mathnb_marimo.projection import text_cell_code, strip_code_fence

from mathnb_marimo.serializer import (
    MathNotebookSerializer,
    is_mathnb_markdown,
    is_mathnb_project_path,
    select_serializer,
)


def _sample_document() -> Document:
    return Document(
        [
            make_block("text", body="## 思路", kind=""),
            make_block("code", body="x = 1"),
            make_block("ink", ref="assets/ink/aaa.json"),
            make_block("code", body="y = x + 1"),
        ]
    )


class TestDetection(unittest.TestCase):
    def test_content_detection(self) -> None:
        self.assertTrue(is_mathnb_markdown("<!-- mathnb:block id=ff type=text -->\nhi"))
        self.assertFalse(is_mathnb_markdown("# plain markdown\n```python\n1+1\n```"))

    def test_project_path_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".mathnb").mkdir()
            (root / ".mathnb" / "project.json").write_text("{}")
            self.assertTrue(is_mathnb_project_path(root / "notebook.md"))
            self.assertFalse(is_mathnb_project_path(root / "other" / "n.md"))

    def test_select_serializer(self) -> None:
        self.assertIsInstance(
            select_serializer("x.md", contents="<!-- mathnb:block id=ff type=text -->"),
            MathNotebookSerializer,
        )
        self.assertIsNone(select_serializer("x.md", contents="# plain"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".mathnb").mkdir()
            (root / ".mathnb" / "project.json").write_text("{}")
            self.assertIsInstance(
                select_serializer(root / "n.md"), MathNotebookSerializer
            )


class TestDeserialize(unittest.TestCase):
    def test_projects_text_and_code(self) -> None:
        doc = _sample_document()
        ir = MathNotebookSerializer().deserialize(encode_markdown(doc))
        self.assertEqual(len(ir.cells), 3)  # text plus two code blocks
        self.assertEqual(
            [c.code for c in ir.cells],
            [text_cell_code("## 思路"), "x = 1", "y = x + 1"],
        )

    def test_filename_is_propagated(self) -> None:
        doc = _sample_document()
        ir = MathNotebookSerializer().deserialize(
            encode_markdown(doc), filepath="/tmp/n.md"
        )
        self.assertEqual(ir.filename, "/tmp/n.md")


class TestSerializeRoundTrip(unittest.TestCase):
    def test_code_edit_preserves_non_code_blocks(self) -> None:
        doc = _sample_document()
        text_block = doc.blocks[0]
        ink_block = doc.blocks[2]

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notebook.md"
            path.write_text(encode_markdown(doc), encoding="utf-8")

            serializer = MathNotebookSerializer()
            ir = serializer.deserialize(
                path.read_text(encoding="utf-8"), filepath=str(path)
            )

            # Edit the second code block's text.
            ir.cells[2].code = "y = x * 10"

            result = serializer.serialize(ir)
            from mathnb.markdown import decode as decode_markdown

            decoded = decode_markdown(result)

            # Non-code blocks preserved verbatim.
            self.assertEqual(decoded.blocks[0].type, "text")
            self.assertEqual(decoded.blocks[0].body, text_block.body)
            self.assertEqual(decoded.blocks[2].type, "ink")
            self.assertEqual(decoded.blocks[2].ref, ink_block.ref)
            # Code edit applied, in place, order preserved.
            self.assertEqual(decoded.blocks[1].type, "code")
            self.assertEqual(strip_code_fence(decoded.blocks[1].body), "x = 1")
            self.assertEqual(strip_code_fence(decoded.blocks[3].body), "y = x * 10")
            # Stable ids survive.
            self.assertEqual([b.id for b in decoded.blocks], [b.id for b in doc.blocks])

    def test_round_trip_deserialize_recovers_edit(self) -> None:
        doc = _sample_document()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notebook.md"
            path.write_text(encode_markdown(doc), encoding="utf-8")

            serializer = MathNotebookSerializer()
            ir = serializer.deserialize(
                path.read_text(encoding="utf-8"), filepath=str(path)
            )
            ir.cells[2].code = "y = x * 10"
            result = serializer.serialize(ir)

            # Reopen the serialized text: the edit is visible to the next load.
            reopened = serializer.deserialize(result, filepath=str(path))
            self.assertEqual(
                [c.code for c in reopened.cells],
                [text_cell_code("## 思路"), "x = 1", "y = x * 10"],
            )

    def test_foreign_cell_is_appended_not_dropped(self) -> None:
        doc = _sample_document()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notebook.md"
            path.write_text(encode_markdown(doc), encoding="utf-8")

            serializer = MathNotebookSerializer()
            ir = serializer.deserialize(
                path.read_text(encoding="utf-8"), filepath=str(path)
            )
            from marimo._schemas.serialization import CellDef

            ir.cells.append(CellDef(code="print('new')", name="user_cell", options={}))

            from mathnb.markdown import decode as decode_markdown

            decoded = decode_markdown(serializer.serialize(ir))
            # 2 original code + 1 appended foreign cell = 3 code blocks.
            code_blocks = [b for b in decoded.blocks if b.type == "code"]
            self.assertEqual(len(code_blocks), 3)
            self.assertEqual(strip_code_fence(code_blocks[-1].body), "print('new')")

    def test_missing_authority_builds_from_ir(self) -> None:
        # No on-disk file: serialize must not crash and should emit code blocks.
        doc = _sample_document()
        serializer = MathNotebookSerializer()
        ir = serializer.deserialize(encode_markdown(doc), filepath="/nonexistent/n.md")
        result = serializer.serialize(ir)
        self.assertIn("<!-- mathnb:block", result)
        self.assertIn("x = 1", result)


if __name__ == "__main__":
    unittest.main()
