"""Real HTTP/storage tests for the document server with compute disabled."""

import copy
import dataclasses
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from unittest.mock import patch

from mathnb.diagram import Diagram, make_arrow
from mathnb.ink import InkDocument, Point, Stroke
from mathnb.storage import ProjectStore

from mathnb import Document, Notebook, make_block
from mathnb_web.server import WorkbenchServer
from mathnb_web.service import DocumentService


class TestDocumentServer(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        store = ProjectStore(self.root)
        project = store.init()
        self.text = make_block("text", body="## Original")
        self.ink = make_block("ink")
        self.diagram = make_block("diagram")
        self.code = make_block("code", body="```python\n1+1\n```")
        self.notebook = Notebook(
            Document([self.text, self.ink, self.diagram, self.code]),
            project,
            {
                self.ink.id: InkDocument(
                    self.ink.id, [Stroke("a" * 32, [Point(1, 2, 0, 0.5)])]
                ),
                self.diagram.id: Diagram(self.diagram.id, [make_arrow(1, 2, 3, 4)]),
            },
        )
        self.notebook.save(store, base_revision=0)
        self.service = DocumentService(self.root)
        self.server = WorkbenchServer(("127.0.0.1", 0), self.service, compute=False)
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
            with urllib.request.urlopen(request) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_save_reopen_ink_diagram_without_compute(self):
        with patch(
            "subprocess.Popen", side_effect=AssertionError("must not start a kernel")
        ):
            status, data = self.request("/api/document")
            self.assertEqual(status, 200)
            original = data["blocks"][1]["ref"]
            data["blocks"][0]["body"] = "## 无内核编辑\n$x^2$"
            data["assets"][self.ink.id]["strokes"].append(
                {
                    "id": "b" * 32,
                    "color": "#123456",
                    "width": 2,
                    "tool": "pen",
                    "points": [{"x": 10, "y": 20, "t": 1, "p": 0.4}],
                }
            )
            data["assets"][self.diagram.id]["objects"][0]["x2"] = 120
            status, saved = self.request("/api/document", data)
            self.assertEqual(status, 200, saved)
            self.assertNotEqual(saved["blocks"][1]["ref"], original)
            self.assertTrue((self.root / original).is_file())
            reopened = DocumentService(self.root).read()
            self.assertEqual(reopened["blocks"][0]["body"], "## 无内核编辑\n$x^2$")
            self.assertEqual(len(reopened["assets"][self.ink.id]["strokes"]), 2)
            self.assertEqual(
                reopened["assets"][self.diagram.id]["objects"][0]["x2"], 120
            )
            self.assertEqual(self.request("/api/run", {"blocks": []})[0], 403)
            self.assertFalse(self.server.run_lock.locked())

    def test_conflicting_clients_cannot_overwrite(self):
        _, a = self.request("/api/document")
        b = copy.deepcopy(a)
        a["blocks"][0]["body"] = "client A"
        self.assertEqual(self.request("/api/document", a)[0], 200)
        b["blocks"][0]["body"] = "client B"
        self.assertEqual(self.request("/api/document", b)[0], 409)
        self.assertEqual(self.service.read()["blocks"][0]["body"], "client A")

    def test_external_markdown_edit_detected_by_digest(self):
        data = self.service.read()
        path = self.root / "notebook.md"
        path.write_text(path.read_text() + "\nexternal editor\n")
        self.assertEqual(self.request("/api/document", data)[0], 409)
        self.assertTrue(path.read_text().endswith("external editor\n"))

    def test_order_identity_and_unknown_blocks(self):
        data = self.service.read()
        ids = [b["id"] for b in data["blocks"]]
        data["blocks"] = list(reversed(data["blocks"]))
        status, saved = self.request("/api/document", data)
        self.assertEqual(status, 200)
        self.assertEqual([b["id"] for b in saved["blocks"]], list(reversed(ids)))
        path = self.root / "notebook.md"
        path.write_text(
            path.read_text()
            + "\n<!-- mathnb:block id=legacy type=future -->\nfuture payload\n"
        )
        data = self.service.read()
        self.assertEqual(data["blocks"][-1]["type"], "unknown")
        self.assertEqual(self.request("/api/document", data)[0], 200)
        data = self.service.read()
        data["blocks"].pop()
        self.assertEqual(self.request("/api/document", data)[0], 400)

    def test_assets_cannot_escape_root_or_read_metadata(self):
        (self.root / "secret.txt").write_text("never expose")
        for ref in (
            "../secret.txt",
            "assets/../secret.txt",
            ".mathnb/project.json",
            "assets/../../outside",
        ):
            with self.assertRaises((ValueError, FileNotFoundError)):
                self.service.asset_path(ref)
        (self.root / "assets" / "link").symlink_to(self.root / "secret.txt")
        with self.assertRaises(ValueError):
            self.service.asset_path("assets/link")

    def test_origin_and_binary_upload_validation(self):
        self.assertEqual(
            self.request(
                "/api/document", self.service.read(), {"Origin": "https://evil.example"}
            )[0],
            403,
        )
        with self.assertRaises(ValueError):
            self.service.upload("book.pdf", b"not a pdf")
        result = self.service.upload("book.pdf", b"%PDF-1.4\n%%EOF")
        self.assertTrue(result["ref"].startswith("assets/books/"))
        data = self.service.read()
        data["blocks"].append(
            dataclasses.asdict(make_block("reference", ref=result["ref"]))
        )
        self.assertEqual(self.request("/api/document", data)[0], 200)
        _, p = self.service.store.load()
        self.assertIn(result["ref"], p.attachments)

    def test_invalid_geometry_and_duplicate_ids_are_rejected(self):
        data = self.service.read()
        data["blocks"].append(data["blocks"][0])
        self.assertEqual(self.request("/api/document", data)[0], 400)
        data = self.service.read()
        data["assets"][self.ink.id]["strokes"][0]["points"][0]["x"] = "not a coordinate"
        self.assertEqual(self.request("/api/document", data)[0], 400)
        data = self.service.read()
        data["assets"][self.diagram.id]["objects"][0]["x2"] = "<script>"
        self.assertEqual(self.request("/api/document", data)[0], 400)

    def test_diagram_bindings_save_reopen_and_invalid_references(self):
        data = self.service.read()
        objects = data["assets"][self.diagram.id]["objects"]
        objects.append({"id": "e" * 32, "type": "point", "x": 50, "y": 70})
        objects[0]["source"] = "e" * 32
        status, saved = self.request("/api/document", data)
        self.assertEqual(status, 200)
        asset = saved["assets"][self.diagram.id]
        self.assertEqual(asset["objects"][0]["source"], "e" * 32)
        self.assertIn('x1="50" y1="70"', Diagram.from_dict(asset).to_svg())
        for invalid in ("f" * 32, [], None, objects[0]["id"]):
            bad = copy.deepcopy(saved)
            bad["assets"][self.diagram.id]["objects"][0]["source"] = invalid
            self.assertEqual(self.request("/api/document", bad)[0], 400)
        self.assertEqual(self.service.read()["revision"], saved["revision"])

    def test_demo_pages_and_path_boundaries(self):
        for name in (
            "index.html",
            "euler.html",
            "geometry.html",
            "demo.js",
            "geometry-review.js",
            "demo.css",
        ):
            with urllib.request.urlopen(self.base + "/demo/" + name) as response:
                self.assertEqual(response.status, 200)
                self.assertGreater(len(response.read()), 100)
        self.assertEqual(self.request("/demo/%2e%2e/README.md")[0], 404)
        self.server.token = "local-test-only"
        self.assertEqual(self.request("/demo/geometry.html")[0], 401)

    def test_restore_creates_new_revision_and_backup_is_complete(self):
        original = self.service.read()
        edited = copy.deepcopy(original)
        edited["blocks"][0]["body"] = "changed"
        self.service.save(edited)
        latest = self.service.read()
        latest["version"] = f"r{original['revision']:06d}"
        restored = self.service.restore(latest)
        self.assertGreater(restored["revision"], original["revision"])
        self.assertEqual(restored["blocks"][0]["body"], "## Original")
        with zipfile.ZipFile(io.BytesIO(self.service.archive())) as z:
            self.assertIn("notebook.md", z.namelist())
            self.assertIn(".mathnb/project.json", z.namelist())
            self.assertTrue(any(n.startswith("assets/ink/") for n in z.namelist()))
            self.assertFalse(any("lock" in n for n in z.namelist()))

    def test_authentication_does_not_leak_project(self):
        self.server.token = "example-local-test-token"
        self.assertEqual(self.request("/api/document")[0], 401)
        self.assertEqual(self.request("/api/login", {"token": "wrong"})[0], 401)
        request = urllib.request.Request(
            self.base + "/api/login",
            data=json.dumps({"token": self.server.token}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request) as r:
            cookie = r.headers["Set-Cookie"].split(";")[0]
        self.assertEqual(
            self.request("/api/document", headers={"Cookie": cookie})[0], 200
        )


class TestExecution(unittest.TestCase):
    setUp = TestDocumentServer.setUp
    tearDown = TestDocumentServer.tearDown
    request = TestDocumentServer.request

    def test_real_explicit_execution_and_error_attribution(self):
        self.server.compute = True
        data = self.service.read()
        data["blocks"][-1]["body"] = (
            "```python\ntotal = sum(n for n in range(1000) if n % 3 == 0 or n % 5 == 0)\ntotal\n```"
        )
        status, result = self.request("/api/run", {"blocks": data["blocks"]})
        self.assertEqual(status, 200, result)
        self.assertEqual(result["cells"][self.code.id]["output"], "233168")
        self.assertEqual(self.service.read()["revision"], data["revision"])
        data["blocks"][-1]["body"] = "```python\n1 / 0\n```"
        status, result = self.request("/api/run", {"blocks": data["blocks"]})
        self.assertEqual(status, 200, result)
        self.assertFalse(result["succeeded"])
        self.assertIn("division by zero", result["cells"][self.code.id]["error"])

    def test_compile_and_message_less_errors_are_reported(self):
        self.server.compute = True
        for code, expected in (
            ("def solve(:", "SyntaxError"),
            ("raise AssertionError()", "AssertionError"),
        ):
            with self.subTest(code=code):
                status, result = self.request(
                    "/api/run",
                    {"blocks": [{"id": self.code.id, "type": "code", "body": code}]},
                )
                self.assertEqual(status, 200, result)
                self.assertFalse(result["succeeded"])
                errors = "\n".join(
                    cell["error"] or "" for cell in result["cells"].values()
                )
                self.assertIn(expected, errors)

    def test_cell_value_is_separate_from_unterminated_stdout(self):
        self.server.compute = True
        status, result = self.request(
            "/api/run",
            {
                "blocks": [
                    {
                        "id": "d" * 32,
                        "type": "code",
                        "body": 'def solve(limit):\n    print("debug: ", end="")\n    return sum(n for n in range(1, limit) if n % 3 == 0 or n % 5 == 0)',
                    },
                    {
                        "id": "e" * 32,
                        "type": "code",
                        "body": 'import json as _json\n_value = solve(1000)\n_json.dumps({"answer": _value})',
                    },
                ]
            },
        )
        self.assertEqual(status, 200, result)
        self.assertTrue(result["succeeded"], result)
        self.assertEqual(
            json.loads(result["cells"]["e" * 32]["output"])["answer"], 233168
        )
        self.assertEqual(result["stdout"], "debug: ")

    def test_one_controlled_execution_at_a_time(self):
        import time

        self.server.compute = True
        data = self.service.read()
        data["blocks"][-1]["body"] = "```python\nimport time\ntime.sleep(2)\n42\n```"
        results = []
        thread = threading.Thread(
            target=lambda: results.append(
                self.request("/api/run", {"blocks": data["blocks"]})
            )
        )
        thread.start()
        deadline = time.monotonic() + 5
        while not self.server.run_lock.locked() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(self.server.run_lock.locked())
        self.assertEqual(self.request("/api/run", {"blocks": data["blocks"]})[0], 409)
        # Document saves do not wait for a running calculation.
        data["blocks"][0]["body"] = "save while computing"
        self.assertEqual(self.request("/api/document", data)[0], 200)
        thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertEqual(results[0][0], 200)
        self.assertEqual(results[0][1]["cells"][self.code.id]["output"], "42")

    def test_timeout_terminates_worker_and_releases_execution_lock(self):
        self.server.compute = True
        self.server.execution_timeout = 0.2
        data = self.service.read()
        data["blocks"][-1]["body"] = "```python\nimport time\ntime.sleep(60)\n```"
        self.assertEqual(self.request("/api/run", {"blocks": data["blocks"]})[0], 408)
        self.assertFalse(self.server.run_lock.locked())
        self.assertEqual(self.request("/api/document", data)[0], 200)
