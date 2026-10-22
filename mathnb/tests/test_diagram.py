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

    def test_bound_arrow_moves_and_survives_anchor_removal(self):
        point = make_point(10, 20)
        arrow = make_arrow(0, 0, 100, 100, source=point.id)
        diagram = Diagram("c" * 32, [point, arrow])
        restored = Diagram.from_json(diagram.to_json())
        restored.objects[0].geo["x"] = 42
        self.assertIn('x1="42" y1="20"', restored.to_svg())
        restored.remove(point.id)
        self.assertNotIn("source", restored.objects[0].geo)
        self.assertEqual(restored.objects[0].geo["x1"], 42)
        self.assertEqual(Diagram.from_json(restored.to_json()).to_dict(), restored.to_dict())

    def test_dangling_or_edge_bindings_are_rejected(self):
        arrow = make_arrow(0, 0, 100, 100, source="missing")
        with self.assertRaisesRegex(ValueError, "point or label"):
            Diagram.from_dict(Diagram("c" * 32, [arrow]).to_dict())
        arrow.geo["source"] = arrow.id
        with self.assertRaises(ValueError):
            Diagram.from_dict(Diagram("c" * 32, [arrow]).to_dict())

    def test_label_escapes_text(self):
        d = Diagram(id="c" * 32)
        from mathnb.diagram import DiagramObject

        d.add(DiagramObject("label", "d" * 32, x=0, y=0, text="a < b & c"))
        self.assertIn("&lt;", d.to_svg())
        self.assertIn("&amp;", d.to_svg())


if __name__ == "__main__":
    unittest.main()
