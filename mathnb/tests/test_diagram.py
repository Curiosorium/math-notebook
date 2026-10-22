import unittest

from mathnb.diagram import Diagram, make_arrow, make_point


class TestDiagram(unittest.TestCase):
    def test_roundtrip(self):
        d = Diagram(id="c" * 32)
        d.add(make_point(1.0, 2.0, color="#111111"))
        d.add(make_arrow(0, 0, 10, 10, color="#222222", width=1.5))
        d2 = Diagram.from_json(d.to_json())
        self.assertEqual(d2.id, d.id)
        self.assertEqual(len(d2.objects), 2)
        self.assertEqual(d2.objects[0].type, "point")
        self.assertEqual(d2.objects[1].type, "arrow")

    def test_svg_contains_objects(self):
        d = Diagram(id="c" * 32)
        d.add(make_arrow(0, 0, 1, 1))
        svg = d.to_svg()
        self.assertIn("<line", svg)
        self.assertIn("marker", svg)

    def test_label_escapes_text(self):
        d = Diagram(id="c" * 32)
        from mathnb.diagram import DiagramObject

        d.add(DiagramObject("label", "d" * 32, x=0, y=0, text="a < b & c"))
        self.assertIn("&lt;", d.to_svg())
        self.assertIn("&amp;", d.to_svg())


if __name__ == "__main__":
    unittest.main()
