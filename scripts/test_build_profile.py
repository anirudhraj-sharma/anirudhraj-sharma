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



def fake_data(repos):
    days = [["2026-12-0%d" % d, 1, 3] for d in range(1, 8)]
    return {"today": "2026-12-07", "calendar": {"days": days, "total": 21},
            "repos": repos,
            "stats": {"total": 21, "current": 7, "longest": 7,
                      "last_push": {"repo": "a", "date": "2026-12-07", "when": "today"} if repos else None}}


def repo(name, desc="", lang="Python"):
    return {"name": name, "description": desc, "language": lang, "stars": 0,
            "pushed_at": "2026-12-07T00:00:00Z"}


class Slicing(unittest.TestCase):
    def card(self, repos):
        c = bp.Card("dark", fake_data(repos), {}, ["#"], {})
        c.layout()
        return c

    def test_each_row_is_its_own_picture(self):
        repos = [repo("alpha", "first"), repo("beta", "second"), repo("gamma", "third")]
        c = self.card(repos)
        parts = c.slices()
        self.assertEqual([p[0] for p in parts], ["top", "row:0", "row:1", "row:2", "bottom"])
        for (_, _, end), (_, start, _) in zip(parts, parts[1:]):
            self.assertEqual(end, start)                  # edge to edge, no gap or overlap
        self.assertEqual(parts[0][1], 0)
        self.assertEqual(parts[-1][2], c.height + bp.TAIL)
        for k, r in enumerate(repos):
            name, y0, y1 = parts[k + 1]
            self.assertEqual(y1 - y0, bp.ROW_H)
            self.assertEqual(y0, int(y0))                 # whole pixels
            svg = c.svg(name, y0, y1)
            self.assertIn(f">{r['name']}<", svg)
            for other in repos:
                if other is not r:
                    self.assertNotIn(f">{other['name']}<", svg)
        self.assertNotIn(">alpha<", c.svg(*parts[0]))
        self.assertNotIn(">gamma<", c.svg(*parts[-1]))

    def test_every_reference_has_its_def(self):
        import re
        c = self.card([repo("alpha", "first"), repo("beta")])
        for part in c.slices():
            svg = c.svg(*part)
            defs = svg.split("<defs>", 1)[1].split("</defs>", 1)[0]
            ids = set(re.findall(r'\bid="([^"]+)"', defs))
            refs = {a or b for a, b in re.findall(r'url\(#([^)]+)\)|href="#([^"]+)"', svg)}
            self.assertLessEqual(refs, ids, part[0])

    def test_window_frame_is_in_every_picture_it_spans(self):
        c = self.card([repo("alpha"), repo("beta")])
        spans = {"top", "row:0", "row:1", "bottom"}
        frames = [segs for segs, s in c.out if segs == spans]
        self.assertEqual(len(frames), 2)                # background and border of the repo window
        for name in ("top", "bottom"):                  # other windows stay in their own picture
            self.assertTrue(any(segs == {name} for segs, _ in c.out))

    def test_no_repos_gives_top_and_bottom(self):
        c = self.card([])
        parts = c.slices()
        self.assertEqual([p[0] for p in parts], ["top", "bottom"])
        self.assertEqual(parts[0][2], parts[1][1])
        self.assertIn("no public repositories yet", c.svg(*parts[0]))


class Readme(unittest.TestCase):
    def test_alt_is_one_line_without_double_period(self):
        block = bp.readme_block([repo("alpha", "Line one.\n\nLine two.")], {})
        self.assertIn('alt="alpha (Python): Line one. Line two. Opens the repository on GitHub."', block)

    def test_prune_removes_only_stale_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            keep = {folder / "alpha-dark.svg", folder / "alpha-light.svg"}
            for f in [*keep, folder / "old-dark.svg", folder / "old-light.svg"]:
                f.write_text("<svg/>", encoding="utf-8")
            gone = bp.prune_rows(keep, folder)
            self.assertEqual({f.name for f in gone}, {"old-dark.svg", "old-light.svg"})
            self.assertEqual({f.name for f in folder.iterdir()}, {"alpha-dark.svg", "alpha-light.svg"})

    def test_update_keeps_crlf_line_endings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "README.md"
            path.write_bytes(f"{bp.README_START}\r\nold\r\n{bp.README_END}\r\n\r\nkeep\r\n".encode())
            bp.update_readme(f"{bp.README_START}\nnew\n{bp.README_END}", path)
            self.assertTrue(path.read_bytes().endswith(b"\r\n\r\nkeep\r\n"))

    def test_block_links_and_escapes(self):
        block = bp.readme_block([repo("alpha", 'A "quoted" <b> & desc')], {"Tools": [{"name": "Git"}]})
        self.assertTrue(block.startswith(bp.README_START) and block.endswith(bp.README_END))
        self.assertIn(f'<a href="https://github.com/{bp.USER}/alpha">', block)
        self.assertIn('srcset="assets/repos/alpha-light.svg"', block)
        self.assertIn("A &quot;quoted&quot; &lt;b&gt; &amp; desc", block)
        self.assertNotIn("\n\n", block)                  # one HTML block: no blank lines
        self.assertEqual(block.count('align="right"'), 3)

    def test_update_between_markers_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "README.md"
            path.write_text(f"{bp.README_START}\nold\n{bp.README_END}\n\nkeep me\n", encoding="utf-8")
            self.assertTrue(bp.update_readme(f"{bp.README_START}\nnew\n{bp.README_END}", path))
            self.assertEqual(path.read_text(encoding="utf-8"),
                             f"{bp.README_START}\nnew\n{bp.README_END}\n\nkeep me\n")

    def test_missing_markers_leave_file_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "README.md"
            path.write_text("no markers\n", encoding="utf-8")
            with mock.patch("sys.stderr"):
                self.assertFalse(bp.update_readme("x", path))
            self.assertEqual(path.read_text(encoding="utf-8"), "no markers\n")


if __name__ == "__main__":
    unittest.main()
