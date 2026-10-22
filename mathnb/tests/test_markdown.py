import unittest

from mathnb import Block, Document, make_block
from mathnb.markdown import decode, encode


class TestMarkdownRoundtrip(unittest.TestCase):
    def _doc(self) -> Document:
        return Document(
            [
                make_block("text", body="思路：求 3 或 5 的倍数之和 $S$。", kind="", title=""),
                make_block(
                    "text",
                    body="**定义** 集合 $A$。",
                    kind="definition",
                    title="定义 1",
                ),
                make_block("code", body="```python\nprint(1 + 1)\n```"),
                make_block("ink", ref="assets/ink/abc.json"),
                make_block("diagram", ref="assets/diagrams/def.json"),
            ]
        )

    def test_roundtrip_preserves_blocks(self):
        doc = self._doc()
        out = encode(doc)
        doc2 = decode(out)
        self.assertEqual(len(doc2.blocks), len(doc.blocks))
        for b1, b2 in zip(doc.blocks, doc2.blocks):
            self.assertEqual(b1.id, b2.id)
            self.assertEqual(b1.type, b2.type)
            self.assertEqual(b1.body, b2.body)
            self.assertEqual(b1.kind, b2.kind)
            self.assertEqual(b1.title, b2.title)
            self.assertEqual(b1.ref, b2.ref)

    def test_title_with_quotes_and_spaces(self):
        doc = Document([make_block("text", body="x", kind="theorem", title='定理 1 "勾股"')])
        doc2 = decode(encode(doc))
        self.assertEqual(doc2.blocks[0].title, '定理 1 "勾股"')

    def test_unknown_block_preserved_verbatim(self):
        text = (
            "<!-- mathnb:block id=zzz type=quiver foo=bar -->\n"
            "RAW BODY LINE\n"
            "<!-- mathnb:block id=%s type=text -->\n\nplain\n"
            % ("a" * 32)
        )
        doc = decode(text)
        self.assertEqual(doc.blocks[0].type, "unknown")
        self.assertEqual(doc.blocks[0].raw_type, "quiver")
        self.assertEqual(doc.blocks[0].raw, ["<!-- mathnb:block id=zzz type=quiver foo=bar -->", "RAW BODY LINE"])
        # re-encoding an unknown block reproduces its source
        self.assertIn("type=quiver", encode(doc))

    def test_leading_content_becomes_text_block(self):
        doc = decode("# Title\n\nSome prose.\n")
        self.assertEqual(len(doc.blocks), 1)
        self.assertEqual(doc.blocks[0].type, "text")
        self.assertIn("# Title", doc.blocks[0].body)

    def test_empty_document(self):
        self.assertEqual(len(decode("")), 0)
        self.assertEqual(len(decode("\n\n")), 0)

    def test_code_body_preserved_exactly(self):
        code = "```python\nimport sympy\nx = 1\n```"
        doc = Document([make_block("code", body=code)])
        self.assertEqual(decode(encode(doc)).blocks[0].body, code)


if __name__ == "__main__":
    unittest.main()
