"""Tests for executing mathnb code blocks via marimo's runtime."""

from __future__ import annotations

import unittest

from mathnb import Document, make_block

from mathnb_marimo.execution import ExecutionResult, execute


class TestExecute(unittest.TestCase):
    def test_no_code_blocks(self) -> None:
        doc = Document([make_block("text", body="hello")])
        result = execute(doc)
        self.assertEqual(result.cell_results, {})
        self.assertTrue(result.succeeded)

    def test_project_euler_sample_executes(self) -> None:
        # The canonical computation task: sum of multiples of 3 or 5 below 1000.
        doc = Document(
            [
                make_block(
                    "code",
                    body=(
                        "total = sum(n for n in range(1000)"
                        " if n % 3 == 0 or n % 5 == 0)"
                    ),
                ),
                make_block("code", body="total"),
            ]
        )
        result = execute(doc)
        self.assertIsInstance(result, ExecutionResult)
        self.assertTrue(result.succeeded)
        self.assertEqual(result.globals.get("total"), 233168)
        # The defining cell yields no output; the referencing cell does.
        blocks = doc.blocks
        self.assertEqual(result.output_for(blocks[0].id), None)
        self.assertEqual(result.output_for(blocks[1].id), 233168)

    def test_dataflow_between_cells(self) -> None:
        doc = Document(
            [
                make_block("code", body="x = 2"),
                make_block("code", body="y = x * 10"),
                make_block("code", body="y + 1"),
            ]
        )
        result = execute(doc)
        self.assertEqual(result.globals.get("x"), 2)
        self.assertEqual(result.globals.get("y"), 20)
        self.assertEqual(result.output_for(doc.blocks[2].id), 21)

    def test_error_is_attributed_to_block(self) -> None:
        doc = Document(
            [
                make_block("code", body="x = 1"),
                make_block("code", body="1 / 0"),
            ]
        )
        result = execute(doc)
        self.assertFalse(result.succeeded)
        failing_id = result.failed_block_id
        self.assertIsNotNone(failing_id)
        self.assertEqual(failing_id, doc.blocks[1].id)
        error = result.error_for(doc.blocks[1].id)
        self.assertIsInstance(error, ZeroDivisionError)

    def test_syntax_error_is_reported_before_marimo_projection(self) -> None:
        for body in ("def solve(:", "```python\ndef solve(:\n```"):
            with self.subTest(body=body):
                block = make_block("code", body=body)
                result = execute(Document([make_block("code", body="x = 1"), block]))
                self.assertFalse(result.succeeded)
                self.assertEqual(result.failed_block_id, block.id)
                self.assertIsInstance(result.error_for(block.id), SyntaxError)

    def test_name_error_is_attributed_to_block(self) -> None:
        doc = Document([make_block("code", body="undefined_name")])
        result = execute(doc)
        self.assertFalse(result.succeeded)
        self.assertEqual(result.failed_block_id, doc.blocks[0].id)
        self.assertIsInstance(result.error_for(doc.blocks[0].id), NameError)


if __name__ == "__main__":
    unittest.main()
