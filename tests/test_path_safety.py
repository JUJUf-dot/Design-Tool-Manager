# -*- coding: utf-8 -*-
"""Path-safety regression tests for Design Tool Manager."""
import tempfile
import unittest
from pathlib import Path

from DesignToolManager import is_within, validate_managed_file


class PathSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "managed"
        self.root.mkdir()
        self.outside = Path(self.temp.name) / "outside"
        self.outside.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def test_accepts_file_inside_managed_root(self):
        item = self.root / "plugin.rb"
        item.write_text("puts :ok", encoding="utf-8")
        self.assertTrue(is_within(item, self.root))
        self.assertEqual(validate_managed_file(item, self.root), item.resolve())

    def test_rejects_path_outside_managed_root(self):
        item = self.outside / "keep.rb"
        item.write_text("keep", encoding="utf-8")
        self.assertFalse(is_within(item, self.root))
        with self.assertRaises(ValueError):
            validate_managed_file(item, self.root)

    def test_rejects_root_itself_and_directories(self):
        with self.assertRaises(ValueError):
            validate_managed_file(self.root, self.root)
        folder = self.root / "nested"
        folder.mkdir()
        with self.assertRaises(ValueError):
            validate_managed_file(folder, self.root)

    def test_rejects_symlink(self):
        target = self.outside / "keep.rb"
        target.write_text("keep", encoding="utf-8")
        link = self.root / "linked.rb"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this platform")
        with self.assertRaises(ValueError):
            validate_managed_file(link, self.root)

    def test_allows_missing_managed_target_only_when_requested(self):
        missing = self.root / "already-removed.rb"
        with self.assertRaises(FileNotFoundError):
            validate_managed_file(missing, self.root)
        self.assertEqual(
            validate_managed_file(missing, self.root, must_exist=False),
            missing.resolve(),
        )


if __name__ == "__main__":
    unittest.main()
