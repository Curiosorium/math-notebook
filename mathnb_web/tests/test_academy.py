import tempfile
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

from mathnb_web.academy import AcademyService


class TestAcademyService(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.service = AcademyService(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def create(self):
        return self.service.create_course({
            "title": "Numerical Analysis",
            "kind": "competition",
            "target_date": "2027-06-01",
            "weekly_hours": "8",
            "days_per_week": "5",
            "current_level": "Calculus and linear algebra",
            "goal": "Prepare for a numerical mathematics competition.",
            "books": ["Numerical Analysis — Chapter 1", "A First Course in Numerical Methods"],
            "overview": "# Syllabus\n\n1. Floating point errors\n2. Interpolation",
        })

    def test_create_persists_editable_markdown_and_lists_course(self):
        course = self.create()
        course_file = self.root / ".mathnb" / "academy" / "courses" / course["id"] / "course.md"
        self.assertTrue(course_file.is_file())
        text = course_file.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n{"))
        self.assertIn("# Syllabus", text)
        self.assertIn("Numerical Analysis", text)
        listed = self.service.list_courses()
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["title"], "Numerical Analysis")
        self.assertEqual(listed[0]["kind"], "competition")

    def test_update_course_and_daily_units_round_trip(self):
        course = self.create()
        course["goal"] = "Master interpolation and numerical integration."
        course["status"] = "active"
        course["days"] = [{
            "number": 1,
            "title": "Floating-point arithmetic",
            "topics": "Machine epsilon; rounding error",
            "reading": "Chapter 1, sections 1.1–1.3",
            "assignment": "Derive machine epsilon and implement a short experiment.",
            "notes": "# My preparation\n\nReview binary representation.",
            "status": "learning",
        }]
        saved = self.service.update_course(course)
        self.assertEqual(saved["goal"], course["goal"])
        self.assertEqual(saved["status"], "active")
        self.assertEqual(len(saved["days"]), 1)
        self.assertEqual(saved["days"][0]["number"], 1)
        self.assertIn("binary representation", saved["days"][0]["notes"])
        daily_files = list((self.root / ".mathnb" / "academy" / "courses" / course["id"] / "daily").glob("*.md"))
        self.assertEqual(len(daily_files), 1)
        self.assertTrue(daily_files[0].read_text(encoding="utf-8").startswith("---\n{"))

    def test_daily_notes_survive_metadata_only_update(self):
        course = self.create()
        course["days"] = [{
            "number": 1, "title": "Interpolation", "topics": "Divided differences",
            "reading": "Chapter 3", "assignment": "Implement Newton interpolation",
            "notes": "My own notes", "status": "planned",
        }]
        saved = self.service.update_course(course)
        day = saved["days"][0]
        updated = self.service.update_course({
            "id": course["id"], "title": "Numerical Analysis — revised",
            "days": [{k: v for k, v in day.items() if k != "notes"}],
        })
        self.assertEqual(updated["days"][0]["notes"], "My own notes")
        self.assertEqual(updated["title"], "Numerical Analysis — revised")

    def test_import_syllabus_preserves_original_and_returns_reviewable_outline(self):
        course = self.create()
        source = "第一章 数学分析\n1. 极限与连续\n2. 微分中值定理\n第二章 线性代数\n- 矩阵"
        result = self.service.import_syllabus(course["id"], source)
        self.assertEqual(result["section_count"], 2)
        self.assertEqual(result["topic_count"], 3)
        self.assertIn("极限与连续", result["markdown"])
        source_path = self.root / ".mathnb" / "academy" / "courses" / course["id"] / result["source"]
        self.assertTrue(source_path.is_file())
        self.assertIn(source, source_path.read_text(encoding="utf-8"))
        saved = self.service.get_course(course["id"])
        self.assertEqual(saved["syllabus_sources"][0]["path"], result["source"])

    def test_pdf_import_extracts_text_and_preserves_original_pdf(self):
        course = self.create()
        pdf_bytes = b"%PDF-1.4\\nmock-pdf-content"
        with patch("mathnb_web.academy.PdfReader") as reader:
            reader.return_value.is_encrypted = False
            reader.return_value.pages = [
                Mock(extract_text=Mock(return_value="第一章 代数\\n1. 群")),
                Mock(extract_text=Mock(return_value="第二章 分析\\n1. 极限")),
            ]
            result = self.service.import_syllabus_pdf(course["id"], pdf_bytes)
        self.assertEqual(result["page_count"], 2)
        self.assertEqual(result["section_count"], 2)
        self.assertEqual(result["topic_count"], 2)
        pdf_path = self.root / ".mathnb" / "academy" / "courses" / course["id"] / result["pdf_source"]
        self.assertEqual(pdf_path.read_bytes(), pdf_bytes)
        text_path = self.root / ".mathnb" / "academy" / "courses" / course["id"] / result["source"]
        self.assertIn("第一章 代数", text_path.read_text(encoding="utf-8"))
        saved = self.service.get_course(course["id"])
        self.assertEqual(saved["syllabus_sources"][0]["page_count"], 2)

    def test_pdf_import_rejects_scanned_or_invalid_pdf(self):
        course = self.create()
        with self.assertRaises(ValueError):
            self.service.import_syllabus_pdf(course["id"], b"not a PDF")
        with patch("mathnb_web.academy.PdfReader") as reader:
            reader.return_value.is_encrypted = False
            reader.return_value.pages = [Mock(extract_text=Mock(return_value=""))]
            with self.assertRaisesRegex(ValueError, "OCR"):
                self.service.import_syllabus_pdf(course["id"], b"%PDF-1.4\\nmock")

    def test_archive_does_not_delete_course_files(self):
        course = self.create()
        archived = self.service.archive_course(course["id"])
        self.assertEqual(archived["status"], "archived")
        self.assertEqual(len(self.service.list_courses()), 1)
        self.assertTrue((self.root / ".mathnb" / "academy" / "courses" / course["id"] / "course.md").is_file())

    def test_rejects_invalid_ids_and_invalid_daily_units(self):
        with self.assertRaises(ValueError):
            self.service.get_course("../outside")
        course = self.create()
        with self.assertRaises(ValueError):
            self.service.update_course({"id": course["id"], "days": [
                {"number": 1, "title": "A"},
                {"number": 1, "title": "B"},
            ]})
        with self.assertRaises(ValueError):
            self.service.update_course({"id": course["id"], "days": [
                {"number": 0, "title": "Invalid day"},
            ]})
        with self.assertRaises(ValueError):
            self.service.create_course({"title": " "})


if __name__ == "__main__":
    unittest.main()
