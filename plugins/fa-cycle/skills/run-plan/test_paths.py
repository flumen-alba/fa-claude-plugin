"""Tests for paths.py. Run: python3 -m unittest discover -s plugins/fa-cycle/skills/run-plan"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402


def short_name(path):
    """The Windows 8.3 short name of path, or None if there is none."""
    import ctypes
    buf = ctypes.create_unicode_buffer(1024)
    n = ctypes.windll.kernel32.GetShortPathNameW(path, buf, len(buf))
    return buf.value if n and buf.value != path else None


class Paths(unittest.TestCase):
    def setUp(self):
        self.real = os.path.realpath(tempfile.mkdtemp(prefix="fa-paths-long-name-"))
        with open(os.path.join(self.real, "plan.md"), "w") as f:
            f.write("x")

    def test_symlink_names_the_same_file(self):
        # macOS: /var is a symlink to /private/var, and git reports the real path.
        link = self.real + "-link"
        try:
            os.symlink(self.real, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("no symlinks here (Windows without Developer Mode)")
        self.addCleanup(os.rmdir if sys.platform == "win32" else os.unlink, link)
        self.assertEqual(paths.key(os.path.join(link, "plan.md")),
                         paths.key(os.path.join(self.real, "plan.md")))
        old = os.getcwd()
        os.chdir(self.real)
        self.addCleanup(os.chdir, old)
        self.assertEqual(paths.rel(os.path.join(link, "plan.md")), "plan.md")

    @unittest.skipUnless(sys.platform == "win32", "8.3 short names exist only on Windows")
    def test_windows_short_name_names_the_same_file(self):
        short = short_name(self.real)
        if not short:
            self.skipTest("8.3 names are turned off on this volume")
        self.assertEqual(paths.key(os.path.join(short, "plan.md")),
                         paths.key(os.path.join(self.real, "plan.md")))
        old = os.getcwd()
        os.chdir(self.real)
        self.addCleanup(os.chdir, old)
        self.assertEqual(paths.rel(os.path.join(short, "plan.md")), "plan.md")

    def test_rel_uses_forward_slashes(self):
        os.makedirs(os.path.join(self.real, "docs", "plans"))
        old = os.getcwd()
        os.chdir(self.real)
        self.addCleanup(os.chdir, old)
        self.assertEqual(paths.rel(os.path.join("docs", "plans", "p.md")), "docs/plans/p.md")


if __name__ == "__main__":
    unittest.main()
