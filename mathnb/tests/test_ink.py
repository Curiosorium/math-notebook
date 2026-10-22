import unittest

from mathnb.ink import DEFAULT_PRESSURE, InkDocument, Point, Stroke, new_stroke


def _square_stroke(sid: str) -> Stroke:
    return Stroke(
        id=sid,
        points=[Point(x, y, i, 0.5) for i, (x, y) in enumerate([(0, 0), (10, 0), (10, 10), (0, 10)])],
        color="#ff0000",
        width=3.0,
    )


class TestInk(unittest.TestCase):
    def test_point_pressure_fallback(self):
        p = Point(1.0, 2.0)
        self.assertEqual(p.p, DEFAULT_PRESSURE)

    def test_stroke_roundtrip(self):
        s = _square_stroke("a" * 32)
        s2 = Stroke.from_dict(s.to_dict())
        self.assertEqual(s2.id, s.id)
        self.assertEqual(s2.color, "#ff0000")
        self.assertEqual(len(s2.points), 4)
        self.assertAlmostEqual(s2.points[2].x, 10.0)

    def test_ink_document_json_roundtrip(self):
        ink = InkDocument(id="b" * 32, strokes=[_square_stroke("a" * 32)])
        ink2 = InkDocument.from_json(ink.to_json())
        self.assertEqual(ink2.id, ink.id)
        self.assertEqual(ink2.strokes[0].points, ink.strokes[0].points)

    def test_lasso_selects_stroke_inside_polygon(self):
        ink = InkDocument(id="b" * 32, strokes=[_square_stroke("a" * 32)])
        lasso = [(5, 5), (15, 5), (15, 15), (5, 15)]
        self.assertEqual(ink.select_strokes(lasso), ["a" * 32])
        # lasso far away selects nothing
        lasso_far = [(100, 100), (110, 100), (110, 110), (100, 110)]
        self.assertEqual(ink.select_strokes(lasso_far), [])

    def test_bounds_and_svg(self):
        ink = InkDocument(id="b" * 32, strokes=[_square_stroke("a" * 32)])
        self.assertEqual(ink.bounds(), (0.0, 0.0, 10.0, 10.0))
        svg = ink.to_svg()
        self.assertIn("<svg", svg)
        self.assertIn("stroke", svg)

    def test_svg_translates_each_axis_independently(self):
        ink = InkDocument(id="b" * 32, strokes=[Stroke(
            id="a" * 32, points=[Point(100, 200), Point(120, 230)]
        )])
        original = ink.to_json()
        svg = ink.to_svg(scale=2, padding=8)
        self.assertIn('viewBox="0 0 56.00 76.00"', svg)
        self.assertIn('M 8.00,8.00 L 48.00,68.00', svg)
        self.assertEqual(ink.to_json(), original)

    def test_document_coordinates_stable(self):
        # A stroke's coordinates are stored verbatim; display transform is not
        # applied to the data.
        p = Point(123.456, 789.012)
        self.assertEqual(p.to_dict(), {"x": 123.456, "y": 789.012, "t": 0.0, "p": 1.0})


if __name__ == "__main__":
    unittest.main()
