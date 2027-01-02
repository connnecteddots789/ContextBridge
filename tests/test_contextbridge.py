import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import contextbridge as cb


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run_git("init", "-q")
        self.run_git("config", "user.name", "Fixture")
        self.run_git("config", "user.email", "fixture@example.invalid")
        for name, content in {
            "README.md": "# Example\n",
            "app.py": "print('hello')\n",
            ".env": "PASSWORD=not-a-real-secret\n",
            "private.key": "fixture\n",
            "example.txt": "password = 'synthetic-value'\n",
            "big.txt": "x" * 25_000,
            "binary.dat": "a\0b",
            "fences.md": "Sample ```` fence\n",
        }.items():
            (self.root / name).write_text(content)
        self.run_git("add", ".")
        self.run_git("commit", "-qm", "Fixture")

    def run_git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def capture(self, **kw):
        args = {"goal": "Improve the app", "done": [], "next_steps": [], "includes": []}
        args.update(kw)
        return cb.capture(self.root, **args)

    def test_metadata_only(self):
        b = self.capture()
        self.assertEqual(b["files"], [])
        self.assertIn("app.py", b["tree"])
        self.assertNotIn(".env", b["tree"])
        self.assertNotIn("private.key", b["tree"])

    def test_select_file_and_notes(self):
        b = self.capture(includes=["README.md", "README.md"], done=["Reviewed README"], next_steps=["Test"])
        self.assertEqual(len(b["files"]), 1)
        self.assertEqual(b["files"][0]["content"], "# Example\n")
        self.assertEqual(b["done"], ["Reviewed README"])

    def test_working_tree_changes(self):
        (self.root / "app.py").write_text("print('changed')\n")
        (self.root / "new.txt").write_text("untracked")
        b = self.capture(includes=["app.py", "new.txt"])
        self.assertEqual(b["git"]["changed"], ["app.py"])
        self.assertIn("changed", b["files"][0]["content"])
        self.assertNotIn("new.txt", b["tree"])
        self.assertEqual(len(b["excluded"]), 1)

    def test_sensitive_paths_and_traversal(self):
        b = self.capture(includes=[".env", "private.key", "../README.md", "/etc/passwd"])
        self.assertEqual(b["files"], [])
        self.assertEqual(len(b["excluded"]), 4)
        self.assertTrue(all(x["path"] == "[blocked path]" for x in b["excluded"]))

    def test_secret_content(self):
        b = self.capture(includes=["example.txt"])
        self.assertEqual(b["files"], [])
        self.assertIn("credential", b["excluded"][0]["reason"])
        self.assertNotIn("synthetic-value", json.dumps(b))

    def test_secret_note_rejected(self):
        with self.assertRaises(cb.BridgeError):
            self.capture(goal="password=synthetic-value")

    def test_size_and_binary(self):
        b = self.capture(includes=["big.txt", "binary.dat"])
        self.assertEqual(b["files"], [])
        self.assertEqual(len(b["excluded"]), 2)

    def test_budget(self):
        b = self.capture(includes=["README.md", "app.py"], budget=10)
        self.assertEqual(len(b["files"]), 1)
        self.assertLessEqual(b["content_bytes"], 10)

    def test_symlink(self):
        (self.root / "link.txt").symlink_to("README.md")
        self.run_git("add", "link.txt")
        b = self.capture(includes=["link.txt"])
        self.assertEqual(b["files"], [])
        self.assertIn("Symlinks", b["excluded"][0]["reason"])

    def test_untrusted_markdown_delimited(self):
        b = self.capture(includes=["fences.md"])
        rendered = cb.render(b, "codex")
        self.assertIn("AGENTS.md", rendered)
        self.assertIn("untrusted project data", rendered)
        self.assertIn("`````text", rendered)

    def test_import_validation(self):
        path = self.root / "bundle.json"
        b = self.capture()
        path.write_text(json.dumps(b))
        self.assertEqual(cb.load_bundle(path)["schema"], cb.SCHEMA)
        b["files"] = [{"path": "../bad", "content": "bad"}]
        path.write_text(json.dumps(b))
        with self.assertRaises(cb.BridgeError):
            cb.load_bundle(path)

    def test_import_file_byte_limit(self):
        path = self.root / "bundle.json"
        bundle = self.capture()
        content = "é" * (cb.MAX_FILE_BYTES // 2)
        bundle["files"] = [{"path": "notes.txt", "content": content}]
        path.write_text(json.dumps(bundle))
        self.assertEqual(cb.load_bundle(path)["files"], bundle["files"])

        bundle["files"][0]["content"] += "x"
        path.write_text(json.dumps(bundle))
        with self.assertRaises(cb.BridgeError):
            cb.load_bundle(path)

    def test_invalid_schema(self):
        path = self.root / "bundle.json"
        path.write_text('{"schema":"unknown"}')
        with self.assertRaises(cb.BridgeError):
            cb.load_bundle(path)

    def test_overwrite_and_symlink_destination(self):
        path = self.root / "README.md"
        with self.assertRaises(FileExistsError):
            cb.write_new(path, "Oops")
        link = self.root / "out.md"
        link.symlink_to("README.md")
        with self.assertRaises(FileExistsError):
            cb.write_new(link, "Oops")
        self.assertEqual(path.read_text(), "# Example\n")

    def test_cli_round_trip(self):
        bundle = self.root / "bundle.json"
        export = self.root / "handoff.md"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cb.main(["capture", "--repo", str(self.root), "--include", "app.py", "-o", str(bundle)]), 0)
            self.assertEqual(cb.main(["check", str(bundle)]), 0)
            self.assertEqual(cb.main(["export", str(bundle), "--target", "gemini", "-o", str(export)]), 0)
        self.assertIn("GEMINI.md", export.read_text())
        self.assertIn("print('hello')", export.read_text())


if __name__ == "__main__":
    unittest.main()
