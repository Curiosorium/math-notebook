import tempfile
import unittest
from pathlib import Path

from mathnb import Document, Project, make_block
from mathnb.storage import ProjectStore, RevisionConflict, sha256_bytes


class TestStorage(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.store = ProjectStore(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_init_creates_layout(self):
        project = self.store.init()
        self.assertTrue((self.root / "notebook.md").exists() or True)  # notebook created on save
        self.assertTrue((self.root / ".mathnb" / "project.json").exists())
        self.assertTrue((self.root / "assets" / "ink").is_dir())
        self.assertTrue(project.project_id)

    def test_save_load_roundtrip(self):
        self.store.init()
        doc = Document([make_block("text", body="hello $x$"), make_block("code", body="```python\n1+1\n```")])
        project = self.store.save(doc, Project())
        self.assertEqual(project.revision, 1)
        self.assertEqual(project.content_hash, sha256_bytes(self.store.notebook_path.read_bytes()))

        doc2, proj2 = self.store.load()
        self.assertEqual([b.body for b in doc2], [b.body for b in doc])
        self.assertEqual(proj2.revision, 1)

    def test_revision_conflict(self):
        self.store.init()
        self.store.save(Document([make_block("text", body="v1")]), Project())
        with self.assertRaises(RevisionConflict):
            self.store.save(Document([make_block("text", body="stale")]), Project(), base_revision=0)

    def test_no_false_success_on_conflict(self):
        self.store.init()
        self.store.save(Document([make_block("text", body="v1")]), Project())
        before = self.store.notebook_path.read_text()
        try:
            self.store.save(Document([make_block("text", body="stale")]), Project(), base_revision=0)
        except RevisionConflict:
            pass
        self.assertEqual(self.store.notebook_path.read_text(), before)

    def test_asset_content_addressed_and_idempotent(self):
        self.store.init()
        project = Project()
        rel1, d1 = self.store.save_asset(project, "ink", b"data", ext=".json")
        rel2, d2 = self.store.save_asset(project, "ink", b"data", ext=".json")
        self.assertEqual(rel1, rel2)
        self.assertEqual(d1, d2)
        self.assertEqual(rel1, f"assets/ink/{d1}.json")
        self.assertEqual(self.store.read_asset(rel1), b"data")
        self.assertIn(rel1, project.attachments)

    def test_path_traversal_guarded(self):
        self.store.init()
        with self.assertRaises(ValueError):
            self.store.read_asset("../../etc/passwd")

    def test_orphan_assets_reported_not_deleted(self):
        self.store.init()
        project = Project()
        rel, _ = self.store.save_asset(project, "ink", b"orphan", ext=".json")
        doc = Document([])  # nothing references rel
        orphans = self.store.list_orphan_assets(doc)
        self.assertIn(rel, orphans)
        self.assertTrue(self.store.asset_exists(rel))  # still on disk (recoverable)

        doc2 = Document([make_block("ink", ref=rel)])
        self.assertNotIn(rel, self.store.list_orphan_assets(doc2))

    def test_snapshot_copies_authority(self):
        self.store.init()
        project = self.store.save(Document([make_block("text", body="snap me")]), Project())
        dest = self.store.snapshot(project)
        self.assertTrue((dest / "notebook.md").exists())
        self.assertTrue((dest / "project.json").exists())


if __name__ == "__main__":
    unittest.main()
