import copy
import dataclasses
import unittest

from mathnb import make_block
from mathnb_web.merge import merge_sequence, merge_text
from mathnb_web.service_errors import Conflict
from mathnb_web.tests import test_document_server as fixture


class TestMerge(unittest.TestCase):
    def test_disjoint_unicode_prose_and_overlapping_edits(self):
        self.assertEqual(
            merge_text("甲\n乙\n", "甲修改\n乙\n", "甲\n乙修改\n"), "甲修改\n乙修改\n"
        )
        with self.assertRaises(Conflict):
            merge_text("original", "first", "second")

    def test_simultaneous_insertion_at_same_text_position_is_explicit(self):
        with self.assertRaises(Conflict):
            merge_text("ab", "aXb", "aYb")

    def test_incompatible_reorders_conflict(self):
        base = [{"id": c, "body": c} for c in "abc"]
        with self.assertRaises(Conflict):
            merge_sequence(
                base,
                [base[1], base[0], base[2]],
                [base[0], base[2], base[1]],
                ("blocks",),
            )


class TestCollaborativeHTTP(unittest.TestCase):
    setUp = fixture.TestDocumentServer.setUp
    tearDown = fixture.TestDocumentServer.tearDown
    request = fixture.TestDocumentServer.request

    def test_two_clients_editing_different_blocks_merge(self):
        original = self.service.read()
        a = copy.deepcopy(original)
        b = copy.deepcopy(original)
        a["blocks"][0]["body"] = "client A text"
        b["blocks"][-1]["body"] = "```python\n42\n```"
        self.assertEqual(self.request("/api/document", a)[0], 200)
        status, merged = self.request("/api/document", b)
        self.assertEqual(status, 200, merged)
        self.assertEqual(merged["blocks"][0]["body"], "client A text")
        self.assertEqual(merged["blocks"][-1]["body"], "```python\n42\n```")

    def test_two_clients_add_ink_strokes_without_loss(self):
        a = self.service.read()
        b = copy.deepcopy(a)
        for doc, letter, x in ((a, "b", 10), (b, "c", 20)):
            doc["assets"][self.ink.id]["strokes"].append(
                {
                    "id": letter * 32,
                    "color": "#123456",
                    "width": 2,
                    "tool": "pen",
                    "points": [{"x": x, "y": 2, "t": 0, "p": 1}],
                }
            )
        self.assertEqual(self.request("/api/document", a)[0], 200)
        status, merged = self.request("/api/document", b)
        self.assertEqual(status, 200, merged)
        self.assertEqual(
            {s["id"] for s in merged["assets"][self.ink.id]["strokes"]},
            {"a" * 32, "b" * 32, "c" * 32},
        )

    def test_delete_versus_concurrent_edit_conflicts(self):
        a = self.service.read()
        b = copy.deepcopy(a)
        a["blocks"] = [block for block in a["blocks"] if block["id"] != self.text.id]
        b["blocks"][0]["body"] = "concurrent text"
        self.assertEqual(self.request("/api/document", a)[0], 200)
        self.assertEqual(self.request("/api/document", b)[0], 409)

    def test_new_blocks_and_independent_settings_merge(self):
        a = self.service.read()
        b = copy.deepcopy(a)
        a["blocks"].append(dataclasses.asdict(make_block("text", body="A new block")))
        b["blocks"].append(dataclasses.asdict(make_block("text", body="B new block")))
        a["settings"]["width"] = "wide"
        b["settings"]["theme"] = "paper"
        self.assertEqual(self.request("/api/document", a)[0], 200)
        status, merged = self.request("/api/document", b)
        self.assertEqual(status, 200, merged)
        self.assertEqual(len(merged["blocks"]), 6)
        self.assertEqual(merged["settings"], {"width": "wide", "theme": "paper"})
