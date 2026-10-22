"""Mixed Markdown transport, execution isolation and lossless save regressions."""

import dataclasses
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mathnb import Document, make_block
from mathnb.markdown import decode, encode
from mathnb_marimo.execution import execute
from mathnb_marimo.projection import (
    cell_name_for,
    parse_cell_name,
    strip_code_fence,
    wrap_code_fence,
    text_cell_code,
    markdown_from_text_cell_code,
    to_marimo_ir,
)
from mathnb_marimo.serializer import MathNotebookSerializer


class TestMixedDocument(unittest.TestCase):
    def test_typed_names(self):
        for kind in ("code", "text", "ink", "diagram", "reference", "image"):
            self.assertEqual(
                parse_cell_name(cell_name_for("a" * 32, kind)), (kind, "a" * 32)
            )
        for name in ("mb_text_abc", "mb_bad_" + "a" * 32, "mb_text_" + "g" * 32):
            self.assertIsNone(parse_cell_name(name))

    def test_text_payload_is_parseable_and_lossless(self):
        source = '## 定理\n$x \\in A$\n"""\n\\\n💡\n'
        import ast

        self.assertEqual(ast.literal_eval(text_cell_code(source)), source)
        self.assertEqual(markdown_from_text_cell_code(text_cell_code(source)), source)
        for value in ("null", "{}", "[]", "1"):
            with self.assertRaises(ValueError):
                markdown_from_text_cell_code(value)

    def test_fences(self):
        for source in ("x = 1", 'print("```")', 's = "````"\ns', ""):
            self.assertEqual(strip_code_fence(wrap_code_fence(source)), source)
        self.assertEqual(strip_code_fence("~~~python\nx = 1\n~~~"), "x = 1")
        self.assertEqual(strip_code_fence("```python\nx = 1"), "```python\nx = 1")

    def test_real_sample_executes(self):
        path = (
            Path(__file__).resolve().parents[2] / "mathnb/samples/sample_a/notebook.md"
        )
        doc = decode(path.read_text())
        result = execute(doc, filename=str(path))
        self.assertTrue(result.succeeded)
        self.assertIn(233168, [r.output for r in result.cell_results.values()])

    def test_text_never_reaches_execution_loader(self):
        from marimo._ast.load import load_notebook_ir

        doc = Document(
            [
                make_block("text", body='raise RuntimeError("never run")'),
                make_block("code", body=wrap_code_fence("6 * 7")),
            ]
        )
        with patch(
            "marimo._ast.load.load_notebook_ir", wraps=load_notebook_ir
        ) as loader:
            result = execute(doc)
        self.assertTrue(result.succeeded)
        self.assertEqual(
            [c.name for c in loader.call_args.args[0].cells],
            [cell_name_for(doc.blocks[1].id)],
        )
        self.assertEqual(result.output_for(doc.blocks[1].id), 42)

    def test_disabled_transport_works_with_upstream_runner(self):
        from marimo._ast.app import InternalApp
        from marimo._ast.load import load_notebook_ir
        from marimo._runtime.app.script_runner import AppScriptRunner

        doc = Document(
            [
                make_block("text", body="# Markdown, not Python!"),
                make_block("code", body="40 + 2"),
            ]
        )
        ir = to_marimo_ir(doc, filename="test.md")
        self.assertTrue(ir.cells[0].options["disabled"])
        outputs, _ = AppScriptRunner(
            InternalApp(load_notebook_ir(ir, filepath="test.md")), filename="test.md"
        ).run()
        self.assertIn(42, outputs.values())

    def test_save_edit_order_and_sidecar(self):
        doc = Document(
            [
                make_block("text", body="## Original", kind="theorem"),
                make_block("ink", ref="assets/ink/original.json"),
                make_block("code", body=wrap_code_fence("1 + 1")),
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notebook.md"
            path.write_text(encode(doc))
            serializer = MathNotebookSerializer()
            ir = serializer.deserialize(path.read_text(), filepath=str(path))
            ir.cells[0].code = text_cell_code("## Edited\n$E=mc^2$")
            ir.cells[1].code = "2 + 2"
            reordered = dataclasses.replace(ir, cells=list(reversed(ir.cells)))
            result = decode(serializer.serialize(reordered))
            self.assertEqual(
                result.ids(), [doc.blocks[2].id, doc.blocks[1].id, doc.blocks[0].id]
            )
            self.assertEqual(result.blocks[1], doc.blocks[1])
            self.assertEqual(result.blocks[2].kind, "theorem")
            self.assertEqual(result.blocks[2].body, "## Edited\n$E=mc^2$")
            self.assertEqual(result.blocks[0].body, wrap_code_fence("2 + 2"))
            path.write_text(encode(result))
            reopened = serializer.deserialize(path.read_text(), filepath=str(path))
            self.assertEqual(
                [c.code for c in reopened.cells],
                ["2 + 2", text_cell_code("## Edited\n$E=mc^2$")],
            )

    def test_deletion_preserves_assets(self):
        doc = Document(
            [
                make_block("text", body="text"),
                make_block("ink", ref="assets/ink/a.json"),
                make_block("code", body="1"),
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notebook.md"
            path.write_text(encode(doc))
            serializer = MathNotebookSerializer()
            ir = serializer.deserialize(path.read_text(), filepath=str(path))
            ir = dataclasses.replace(ir, cells=[])
            self.assertEqual(decode(serializer.serialize(ir)).blocks, [doc.blocks[1]])

    def test_missing_authority_preserves_text_identity(self):
        doc = Document([make_block("text", body="## hello")])
        serializer = MathNotebookSerializer()
        ir = serializer.deserialize(encode(doc))
        self.assertEqual(decode(serializer.serialize(ir)).blocks, doc.blocks)

    def test_invalid_or_duplicate_payload_refuses_save(self):
        doc = Document([make_block("text", body="original")])
        serializer = MathNotebookSerializer()
        ir = serializer.deserialize(encode(doc))
        with self.assertRaises(ValueError):
            serializer.serialize(dataclasses.replace(ir, cells=ir.cells * 2))
        ir.cells[0].code = "{}"
        with self.assertRaises(ValueError):
            serializer.serialize(ir)

    def test_fork_dispatches_mathnb_and_leaves_plain_markdown(self):
        from marimo._session.notebook.serializer import get_notebook_serializer

        self.assertIsInstance(
            get_notebook_serializer(
                Path("x.md"), encode(Document([make_block("text", body="hello")]))
            ),
            MathNotebookSerializer,
        )
        self.assertNotIsInstance(
            get_notebook_serializer(Path("x.md"), "# ordinary markdown"),
            MathNotebookSerializer,
        )
