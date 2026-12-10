"""Unit tests for build_profile.py. Run: python -m unittest (from the repo root)."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_profile as bp  # noqa: E402


class PortraitSelection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        p1 = mock.patch.object(bp, "SCRIPTS", self.dir)
        p2 = mock.patch.object(bp, "PORTRAIT_FILE", self.dir / "portrait.txt")
        p1.start(); p2.start()
        self.addCleanup(p1.stop); self.addCleanup(p2.stop)

    def test_theme_files_are_used(self):
        (self.dir / "portrait-dark.txt").write_text("D\n", encoding="utf-8")
        (self.dir / "portrait-light.txt").write_text("L\n", encoding="utf-8")
        (self.dir / "portrait.txt").write_text("X\n", encoding="utf-8")
        self.assertEqual(bp.portrait_path("dark").name, "portrait-dark.txt")
        self.assertEqual(bp.portrait_path("light").name, "portrait-light.txt")
        self.assertEqual(bp.read_portrait("dark"), ["D"])
        self.assertEqual(bp.read_portrait("light"), ["L"])

    def test_fallback_to_shared_file(self):
        (self.dir / "portrait-dark.txt").write_text("D\n", encoding="utf-8")
        (self.dir / "portrait.txt").write_text("X\n", encoding="utf-8")
        self.assertEqual(bp.read_portrait("dark"), ["D"])
        self.assertEqual(bp.portrait_path("light").name, "portrait.txt")
        self.assertEqual(bp.read_portrait("light"), ["X"])

    def test_nothing_available(self):
        self.assertEqual(bp.read_portrait("dark"), [])


class Centring(unittest.TestCase):
    def test_common_left_margin_is_trimmed(self):
        rows = bp.trim_portrait("    ab\n      cd\n    e\n")
        self.assertEqual(rows, ["ab  ", "  cd", "e   "])

    def test_rows_padded_to_equal_width(self):
        rows = bp.trim_portrait("a\nbbb\n \n")
        self.assertEqual({len(r) for r in rows}, {3})

    def test_blank_edges_removed_inner_blanks_kept(self):
        rows = bp.trim_portrait("\n\nab\n\ncd\n\n")
        self.assertEqual(rows, ["ab", "  ", "cd"])

    def test_empty(self):
        self.assertEqual(bp.trim_portrait(""), [])


class Streaks(unittest.TestCase):
    @staticmethod
    def days(counts):
        return [(f"2026-01-{i + 1:02d}", 0, c) for i, c in enumerate(counts)]

    def test_basic(self):
        self.assertEqual(bp.streaks(self.days([1, 2, 0, 3, 4, 5])), (3, 3))

    def test_today_empty_does_not_break_current(self):
        self.assertEqual(bp.streaks(self.days([0, 1, 1, 0])), (2, 2))

    def test_longest_earlier_than_current(self):
        self.assertEqual(bp.streaks(self.days([1, 1, 1, 1, 0, 0, 2])), (1, 4))

    def test_broken_two_days_ago(self):
        self.assertEqual(bp.streaks(self.days([1, 1, 0, 0])), (0, 2))

    def test_empty_and_all_zero(self):
        self.assertEqual(bp.streaks([]), (0, 0))
        self.assertEqual(bp.streaks(self.days([0, 0, 0])), (0, 0))


if __name__ == "__main__":
    unittest.main()
