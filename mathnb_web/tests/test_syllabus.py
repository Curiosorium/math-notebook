import unittest

from mathnb_web.syllabus import parse_syllabus


class TestSyllabusParser(unittest.TestCase):
    def test_groups_chapters_and_bullets_without_inventing_topics(self):
        source = """考试范围
第一章 数学分析
1. 极限与连续
2. 微分中值定理

第二章 线性代数
- 矩阵运算
- 线性方程组
"""
        result = parse_syllabus(source)
        self.assertEqual(result["section_count"], 2)
        self.assertEqual(result["topic_count"], 4)
        self.assertEqual(result["sections"][0]["title"], "第一章 数学分析")
        self.assertEqual(result["sections"][0]["topics"], ["极限与连续", "微分中值定理"])
        self.assertEqual(result["sections"][1]["topics"], ["矩阵运算", "线性方程组"])
        self.assertIn("极限与连续", result["markdown"])
        self.assertNotIn("特征值", result["markdown"])

    def test_markdown_headings_and_unclassified_lines(self):
        result = parse_syllabus("# Calculus\n\nContinuity\n- Derivatives\n")
        self.assertEqual(result["section_count"], 1)
        self.assertEqual(result["sections"][0]["title"], "Calculus")
        self.assertEqual(result["sections"][0]["topics"], ["Continuity", "Derivatives"])

    def test_empty_and_oversized_input_are_rejected(self):
        with self.assertRaises(ValueError):
            parse_syllabus("  \n ")
        with self.assertRaises(ValueError):
            parse_syllabus("x" * 200_001)

    def test_source_line_numbers_are_retained(self):
        result = parse_syllabus("第一章 代数\n\n- 群\n- 环")
        self.assertEqual(result["sections"][0]["source_lines"], [1, 3, 4])


if __name__ == "__main__":
    unittest.main()
