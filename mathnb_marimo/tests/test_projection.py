"""Tests for the mathnb -> marimo code projection adapter."""

from __future__ import annotations

import unittest

from mathnb import Document, make_block

from mathnb_marimo.projection import (
    apply_code_sources,
    text_cell_code,
    strip_code_fence,
    block_id_from_cell_name,
    cell_name_for,
    code_sources_from_ir,
    project_document,
    to_marimo_ir,
)


def _make_document() -> Document:
    # text / code / ink / code / text / reference / code  -> 3 code blocks
    return Document(
        [
            make_block("text", body="## intro", kind=""),
            make_block("code", body="x = 1"),
            make_block("ink", ref="ink/abc.svg"),
            make_block("code", body="y = x + 1"),
            make_block("text", body="a lemma", kind="lemma"),
            make_block("reference", ref="books/foo.pdf"),
            make_block("code", body="z = y * 2"),
        ]
    )


class TestCellName(unittest.TestCase):
    def test_round_trip(self) -> None:
        block_id = "a" * 32
        name = cell_name_for(block_id)
        self.assertTrue(name.startswith("mb_"))
        self.assertEqual(block_id_from_cell_name(name), block_id)

    def test_rejects_invalid_id(self) -> None:
        with self.assertRaises(ValueError):
            cell_name_for("not-hex")

    def test_unknown_cell_name_returns_none(self) -> None:
        self.assertIsNone(block_id_from_cell_name("__"))
        self.assertIsNone(block_id_from_cell_name("plain_cell"))
        self.assertIsNone(block_id_from_cell_name(None))  # type: ignore[arg-type]

    def test_internal_marimo_names_are_never_produced(self) -> None:
        # The prefix guarantees our names are never "_" / "__", which marimo
        # would strip as internal.
        for _ in range(8):
            name = cell_name_for("f" * 32)
            self.assertNotIn(name, ("_", "__"))


class TestProjectDocument(unittest.TestCase):
    def test_code_blocks_only_in_order(self) -> None:
        doc = _make_document()
        projection = project_document(doc)
        self.assertEqual(len(projection), 3)
        self.assertEqual(
            projection.code_block_ids,
            [doc.blocks[1].id, doc.blocks[3].id, doc.blocks[6].id],
        )

    def test_document_index_preserves_position(self) -> None:
        doc = _make_document()
        projection = project_document(doc)
        self.assertEqual(
            [e.document_index for e in projection.entries],
            [1, 3, 6],
        )
        self.assertEqual([e.cell_index for e in projection.entries], [0, 1, 2])

    def test_entry_lookups(self) -> None:
        doc = _make_document()
        projection = project_document(doc)
        block_id = doc.blocks[3].id
        entry = projection.entry_for_block(block_id)
        self.assertIsNotNone(entry)
        self.assertEqual(entry.cell_index, 1)  # type: ignore[union-attr]
        self.assertEqual(
            projection.entry_for_cell_name(entry.cell_name),
            entry,  # type: ignore[union-attr]
        )


class TestMarimoIR(unittest.TestCase):
    def test_to_ir_projects_code_with_stable_names(self) -> None:
        doc = _make_document()
        ir = to_marimo_ir(doc)
        self.assertEqual(len(ir.cells), 5)
        # Cell bodies and names follow document order.
        self.assertEqual(
            [c.code for c in ir.cells],
            [
                text_cell_code("## intro"),
                "x = 1",
                "y = x + 1",
                text_cell_code("a lemma"),
                "z = y * 2",
            ],
        )
        for block, cell in zip(
            [doc.blocks[1], doc.blocks[3], doc.blocks[6]],
            [c for c in ir.cells if not c.options.get("disabled")],
            strict=True,
        ):
            self.assertEqual(cell.name, cell_name_for(block.id))

    def test_ir_round_trips_code_sources(self) -> None:
        doc = _make_document()
        ir = to_marimo_ir(doc)
        projection = project_document(doc)
        sources = code_sources_from_ir(ir, projection)
        self.assertEqual(
            sources,
            {
                doc.blocks[1].id: "x = 1",
                doc.blocks[3].id: "y = x + 1",
                doc.blocks[6].id: "z = y * 2",
            },
        )

    def test_foreign_cells_are_ignored_on_readback(self) -> None:
        # Simulate marimo adding an unrelated named cell; it must not be
        # attributed to any mathnb block.
        doc = _make_document()
        ir = to_marimo_ir(doc)
        from marimo._schemas.serialization import CellDef

        ir.cells.append(CellDef(code="print(1)", name="user_added_cell", options={}))
        sources = code_sources_from_ir(ir, project_document(doc))
        self.assertNotIn("user_added_cell", sources)
        self.assertEqual(len(sources), 3)


class TestApplyCodeSources(unittest.TestCase):
    def test_updates_code_blocks_in_place(self) -> None:
        doc = _make_document()
        block_id = doc.blocks[1].id
        apply_code_sources(doc, {block_id: "x = 99"})
        self.assertEqual(strip_code_fence(doc.by_id(block_id).body), "x = 99")

    def test_rejects_non_code_block(self) -> None:
        doc = _make_document()
        text_id = doc.blocks[0].id
        with self.assertRaises(KeyError):
            apply_code_sources(doc, {text_id: "nope"})

    def test_rejects_unknown_block(self) -> None:
        doc = _make_document()
        with self.assertRaises(KeyError):
            apply_code_sources(doc, {"0" * 32: "nope"})


if __name__ == "__main__":
    unittest.main()
