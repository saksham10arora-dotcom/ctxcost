import json
import os
import subprocess
import sys
import tempfile
import unittest

from ctxcost import count_tokens, ignored, scan


class TestIgnoreRules(unittest.TestCase):
    def test_default_lockfile_ignored(self):
        rules = ["*-lock.json", "node_modules/*"]
        self.assertTrue(ignored("package-lock.json", False, rules))
        self.assertTrue(ignored(os.path.join("a", "node_modules", "x.js"), False, rules))

    def test_normal_file_kept(self):
        self.assertFalse(ignored("src/main.py", False, ["*.pyc"]))

    def test_wildcard_anywhere(self):
        self.assertTrue(ignored(os.path.join("deep", "nested", "x.min.js"), False, ["*.min.js"]))


class TestScan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        with open(os.path.join(self.tmp, "big.md"), "w") as f:
            f.write("word " * 4000)          # 20,000 chars
        with open(os.path.join(self.tmp, "small.py"), "w") as f:
            f.write("print(1)\n")
        os.makedirs(os.path.join(self.tmp, ".venv"))
        with open(os.path.join(self.tmp, ".venv", "junk.txt"), "w") as f:
            f.write("x" * 10000)

    def test_totals_and_exclusion(self):
        r = scan(self.tmp)
        self.assertEqual(r["files_scanned"], 2)
        big = next(f for f in r["top"] if f["file"] == "big.md")
        self.assertEqual(big["chars"], 20000)
        self.assertLessEqual(big["tokens_est"], 5000)
        self.assertEqual(r["total_chars"], 20009)
        self.assertEqual(r["binary_skipped"], 0)

    def test_single_file_target(self):
        r = scan(os.path.join(self.tmp, "small.py"))
        self.assertEqual(r["files_scanned"], 1)


class TestCountTokens(unittest.TestCase):
    def test_fallback_estimate(self):
        import types
        fake = types.ModuleType("tiktoken")

        def boom(*a, **k):
            raise ImportError("simulated missing tokenizer")

        fake.get_encoding = boom
        saved = sys.modules.get("tiktoken")
        sys.modules["tiktoken"] = fake
        try:
            self.assertEqual(count_tokens("abcd" * 10), 10)
        finally:
            if saved is not None:
                sys.modules["tiktoken"] = saved
            else:
                sys.modules.pop("tiktoken", None)

    def test_with_optional_tiktoken(self):
        n = count_tokens("abcd" * 10)
        self.assertGreater(n, 0)
        self.assertLessEqual(n, 40)


class TestCLI(unittest.TestCase):
    def test_json_output_shape(self):
        out = subprocess.run(
            [sys.executable, "ctxcost.py", ".", "--json", "--top", "3"],
            capture_output=True, text=True)
        data = json.loads(out.stdout)
        for key in ("files_scanned", "tokens_est", "top", "window"):
            self.assertIn(key, data)
        self.assertGreater(len(data["top"]), 0)

    def test_window_names(self):
        for w in ("claude", "gpt", "gemini", "64000"):
            out = subprocess.run(
                [sys.executable, "ctxcost.py", "ctxcost.py", "--window", w],
                capture_output=True, text=True)
            self.assertIn("CTXCOST", out.stdout)


if __name__ == "__main__":
    unittest.main()
