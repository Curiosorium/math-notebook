import unittest

from mathnb import Block, Document, make_block


class TestModel(unittest.TestCase):
    def test_make_block(self):
        b = make_block("text", body="hello", kind="theorem", title="定理 1")
        self.assertEqual(b.type, "text")
        self.assertEqual(b.kind, "theorem")
        self.assertEqual(len(b.id), 32)

    def test_reject_unknown_type(self):
        with self.assertRaises(ValueError):
            Block(id="a" * 32, type="nope")

    def test_insert_move_remove(self):
        doc = Document([make_block("text", body="a"), make_block("text", body="b")])
        c = make_block("text", body="c")
        doc.insert(1, c)
        self.assertEqual([b.body for b in doc], ["a", "c", "b"])
        doc.move(c.id, 0)
        self.assertEqual([b.body for b in doc], ["c", "a", "b"])
        doc.remove(c.id)
        self.assertEqual([b.body for b in doc], ["a", "b"])

    def test_reorder_keeps_ids(self):
        a, b, c = (make_block("text", body=x) for x in ("a", "b", "c"))
        doc = Document([a, b, c])
        original_ids = doc.ids()
        doc.reorder([c.id, a.id, b.id])
        # ids are identity and never change under reorder
        self.assertEqual(doc.ids(), [c.id, a.id, b.id])
        self.assertEqual(set(doc.ids()), set(original_ids))

    def test_duplicate_id_rejected(self):
        a = make_block("text")
        b = Block(id=a.id, type="text")
        with self.assertRaises(ValueError):
            Document([a, b]).validate()


if __name__ == "__main__":
    unittest.main()
