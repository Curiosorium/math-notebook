import unittest

from mathnb import coerce_id, is_valid_id, new_id


class TestIds(unittest.TestCase):
    def test_new_id_is_valid_and_unique(self):
        a, b = new_id(), new_id()
        self.assertTrue(is_valid_id(a))
        self.assertTrue(is_valid_id(b))
        self.assertEqual(len(a), 32)
        self.assertNotEqual(a, b)

    def test_coerce_accepts_valid(self):
        self.assertEqual(coerce_id("a" * 32), "a" * 32)

    def test_coerce_rejects_invalid(self):
        for bad in ("", "abc", "A" * 32, "g" * 32, "a" * 31):
            with self.assertRaises(ValueError):
                coerce_id(bad)


if __name__ == "__main__":
    unittest.main()
