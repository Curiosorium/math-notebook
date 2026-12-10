import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from mathnb.storage import ProjectStore
from mathnb_web.server import WorkbenchServer
from mathnb_web.service import DocumentService


class TestAcademyHttp(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        ProjectStore(self.root).init()
        self.server = WorkbenchServer(("127.0.0.1", 0), DocumentService(self.root), compute=False)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def request(self, path, body=None, headers=None):
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        try:
            with urllib.request.urlopen(request) as response:
                payload = json.load(response) if response.headers.get_content_type() == "application/json" else response.read()
                return response.status, payload
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def test_course_create_list_read_update_and_archive(self):
        self.assertEqual(self.request("/api/academy/courses"), (200, []))
        status, created = self.request("/api/academy/courses", {
            "title": "Computational Mathematics",
            "kind": "competition",
            "goal": "Prepare a complete study plan.",
            "books": ["Numerical Analysis"],
            "overview": "# Syllabus\n\nInterpolation and integration.",
        })
        self.assertEqual(status, 201)
        course_id = created["id"]
        self.assertEqual(created["title"], "Computational Mathematics")
        status, loaded = self.request("/api/academy/course?id=" + course_id)
        self.assertEqual(status, 200)
        self.assertEqual(loaded["books"], ["Numerical Analysis"])
        loaded["days"] = [{
            "number": 1, "title": "Interpolation", "topics": "Divided differences",
            "reading": "Chapter 3", "assignment": "Implement Newton interpolation",
            "notes": "My handwritten work will be attached later.", "status": "planned",
        }]
        status, updated = self.request("/api/academy/course", loaded)
        self.assertEqual(status, 200)
        self.assertEqual(updated["days"][0]["title"], "Interpolation")
        daily_dir = self.root / ".mathnb" / "academy" / "courses" / course_id / "daily"
        self.assertEqual(len(list(daily_dir.glob("*.md"))), 1)
        status, archived = self.request("/api/academy/archive", {"id": course_id})
        self.assertEqual(status, 200)
        self.assertEqual(archived["status"], "archived")
        self.assertTrue((self.root / ".mathnb" / "academy" / "courses" / course_id / "course.md").is_file())

    def test_syllabus_import_route_archives_source(self):
        _, created = self.request("/api/academy/courses", {
            "title": "Algebra Exam", "kind": "competition",
        })
        status, parsed = self.request("/api/academy/import-syllabus", {
            "id": created["id"],
            "text": "第一章 代数\\n1. 群\\n2. 环",
        })
        self.assertEqual(status, 200)
        self.assertEqual(parsed["section_count"], 1)
        self.assertEqual(parsed["topic_count"], 2)
        source = self.root / ".mathnb" / "academy" / "courses" / created["id"] / parsed["source"]
        self.assertTrue(source.is_file())

    def test_academy_endpoints_require_authentication(self):
        self.server.token = "local-test-token"
        self.assertEqual(self.request("/api/academy/courses")[0], 401)
        self.assertEqual(self.request("/api/academy/courses", {"title": "Should not save"})[0], 401)


if __name__ == "__main__":
    unittest.main()
