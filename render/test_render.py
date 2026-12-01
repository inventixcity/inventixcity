#!/usr/bin/env python3
"""Tests for render.py, run against a mock run directory written by mock.py.

  python3 -m unittest discover -s render -p 'test_*.py' -v
"""
import copy
import json
import os
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock  # noqa: E402
import render  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"
MAX_SVG_BYTES = 150 * 1024


def load_run(path):
    with open(os.path.join(path, "run.json"), encoding="utf-8") as f:
        run = json.load(f)
    frames = []
    for cp in run["checkpoints"]:
        with open(os.path.join(path, cp["frame"]), "rb") as f:
            frames.append(f.read())
    with open(os.path.join(path, run["int8_frame"]), "rb") as f:
        int8_raw = f.read()
    return run, frames, int8_raw


class MockRunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        mock.main(cls.tmp.name)
        cls.mock_run, cls.frames, cls.int8_raw = load_run(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def build(self, theme="dark", **metrics):
        run = copy.deepcopy(self.mock_run)
        run["metrics"].update(metrics)
        return render.build(run, self.frames, self.int8_raw, theme)

    def headline(self, svg):
        """Text of the large heading in the INT8 group (class "q")."""
        root = ET.fromstring(svg)
        for g in root.iter(SVG + "g"):
            if g.get("class") == "q":
                return g.find(SVG + "text").text
        self.fail("no INT8 group in the SVG")


class Rgb332Test(unittest.TestCase):
    def test_cube_corners(self):
        # Each channel is widened by repeating its bits, so a full channel is 0xFF, not 0xE0/0xC0.
        cases = {
            0x00: (0x00, 0x00, 0x00),
            0xFF: (0xFF, 0xFF, 0xFF),
            0xE0: (0xFF, 0x00, 0x00),
            0x1C: (0x00, 0xFF, 0x00),
            0x03: (0x00, 0x00, 0xFF),
        }
        for c, want in cases.items():
            with self.subTest(c=hex(c)):
                self.assertEqual(render.rgb332(c), want)

    def test_bit_replication(self):
        # The lowest step of each channel: 3-bit 001 widens to 0x24, 2-bit 01 to 0x55.
        self.assertEqual(render.rgb332(0x20), (0x24, 0x00, 0x00))
        self.assertEqual(render.rgb332(0x04), (0x00, 0x24, 0x00))
        self.assertEqual(render.rgb332(0x01), (0x00, 0x00, 0x55))

    def test_every_value_in_range(self):
        for c in range(256):
            for channel in render.rgb332(c):
                self.assertTrue(0 <= channel <= 255)


class FramePngTest(MockRunTest):
    def chunks(self, png):
        pos = 8
        while pos < len(png):
            (length,) = struct.unpack(">I", png[pos:pos + 4])
            kind = png[pos + 4:pos + 8]
            data = png[pos + 8:pos + 8 + length]
            (crc,) = struct.unpack(">I", png[pos + 8 + length:pos + 12 + length])
            self.assertEqual(crc, zlib.crc32(kind + data) & 0xFFFFFFFF, kind)
            yield kind, data
            pos += 12 + length

    def test_valid_png(self):
        png = render.frame_png(self.frames[0])
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        chunks = list(self.chunks(png))
        kinds = [k for k, _ in chunks]
        self.assertEqual(kinds[0], b"IHDR")
        self.assertEqual(kinds[-1], b"IEND")
        self.assertIn(b"PLTE", kinds)
        width, height, depth, colour_type = struct.unpack(">IIBB", chunks[0][1][:10])
        self.assertEqual((width, height), (384, 384))
        self.assertEqual(depth, 8)
        self.assertEqual(colour_type, 3)  # palette

    def test_pixels_round_trip(self):
        raw = self.frames[-1]
        chunks = dict(self.chunks(render.frame_png(raw)))
        plte = chunks[b"PLTE"]
        palette = [tuple(plte[i:i + 3]) for i in range(0, len(plte), 3)]
        self.assertLessEqual(len(palette), 256)
        data = zlib.decompress(chunks[b"IDAT"])
        stride = 1 + render.FIELD
        self.assertEqual(len(data), stride * render.FIELD)
        for y, x in ((0, 0), (31, 17), (63, 63), (10, 50)):
            row = data[(y * render.SCALE) * stride:(y * render.SCALE + 1) * stride]
            self.assertEqual(row[0], 0)  # filter type none
            px = palette[row[1 + x * render.SCALE]]
            self.assertEqual(px, render.rgb332(raw[y * 64 + x]))

    def test_rejects_wrong_size(self):
        for size in (0, 4095, 4097, 8192):
            with self.subTest(size=size), self.assertRaises(ValueError):
                render.frame_png(bytes(size))


class BuildTest(MockRunTest):
    def test_well_formed_with_title(self):
        for theme in render.THEMES:
            with self.subTest(theme=theme):
                root = ET.fromstring(self.build(theme))
                self.assertEqual(root.tag, SVG + "svg")
                title = root.find(SVG + "title")
                self.assertIsNotNone(title)
                self.assertTrue(title.text.strip())
                self.assertIsNotNone(root.find(SVG + "desc"))

    def test_one_image_per_checkpoint_plus_int8(self):
        root = ET.fromstring(self.build())
        images = list(root.iter(SVG + "image"))
        self.assertEqual(len(images), len(self.mock_run["checkpoints"]) + 1)
        self.assertEqual([i.get("class") for i in images],
                         [f"f{i}" for i in range(len(self.mock_run["checkpoints"]))] + ["q"])
        for image in images:
            self.assertTrue(image.get("{http://www.w3.org/1999/xlink}href").startswith("data:image/png;base64,"))

    def test_size_budget(self):
        for theme in render.THEMES:
            with self.subTest(theme=theme):
                self.assertLess(len(self.build(theme).encode("utf-8")), MAX_SVG_BYTES)

    def test_headline_pluralisation(self):
        cases = {0: "INT8 · no cell flipped", 1: "INT8 · 1 cell flipped", 2: "INT8 · 2 cells flipped",
                 37: "INT8 · 37 cells flipped"}
        for flips, want in cases.items():
            with self.subTest(grid_flips=flips):
                self.assertEqual(self.headline(self.build(grid_flips=flips)), want)

    def test_title_pluralisation(self):
        # The title is what screen readers announce, so it has to agree with the headline.
        cases = {0: ": no cell changes class after", 1: ": 1 of 4,096 cells changes class after",
                 2: ": 2 of 4,096 cells change class after", 1234: ": 1,234 of 4,096 cells change class after"}
        for flips, want in cases.items():
            with self.subTest(grid_flips=flips):
                title = ET.fromstring(self.build(grid_flips=flips)).find(SVG + "title").text
                self.assertIn(want, title)

    def test_reduced_motion(self):
        root = ET.fromstring(self.build())
        css = root.find(SVG + "style").text.replace(" ", "")
        self.assertIn("@media(prefers-reduced-motion:reduce)", css)
        rule = css.split("@media(prefers-reduced-motion:reduce)", 1)[1]
        self.assertTrue(rule.startswith("{*{animation:none!important}}"), rule[:60])

    def test_still_frame_shows_int8(self):
        # With animation off only the INT8 frame and its labels may be visible.
        css = ET.fromstring(self.build()).find(SVG + "style").text
        self.assertIn(".q{opacity:1;", css)
        for i in range(len(self.mock_run["checkpoints"])):
            self.assertIn(f".f{i}{{opacity:0;", css)

    def test_escapes_text(self):
        run = copy.deepcopy(self.mock_run)
        run["date_label"] = "1 <Dec> & 2026"
        run["commits"] = {"ML-Framework": "a&b", "inventixVM": "<c>"}
        ET.fromstring(render.build(run, self.frames, self.int8_raw, "light"))


class PanelTest(MockRunTest):
    """Every panel must parse and stay small, with live data and with none at all."""

    DATA = {
        "repos": {"inventixVM": {"ci": "success"}, "inventixdb": {"ci": "none"}, "ML-Framework": {"ci": "failure"}},
        "week": {"label": "Week 2", "start": "2026-12-07", "end": "2026-12-13", "repos": [
            {"name": "inventixVM", "public": True, "milestone": {"closed": 1, "total": 4, "issues": [
                {"number": 5, "title": "Compile the interpreter to WebAssembly & <friends>", "state": "closed"},
                {"number": 6, "title": "x" * 80, "state": "open"}]}},
            {"name": "hidayah", "public": False, "milestone": None}]},
        "db_split": "closed",
        "exam_health": {"status": 200, "ms": 312},
        "stats": {"contributions": 400, "weekly": [0] * 20 + [3, 9, 0, 1, 45, 69], "weeks_end": "2026-11-30",
                  "longest_streak": 5, "current_streak": 2, "prs_merged": 14, "stars": 6, "public_repos": 24,
                  "followers": 17, "languages": [{"name": "C", "share": 0.6, "color": "#555555"},
                                                 {"name": "Rust<x>", "share": 0.4, "color": None}]},
        "seeds": {"total": 2, "recent": [{"issue": 9, "user": "someone", "seed": 42, "flips": 12, "date": "2026-12-01"}]},
    }

    def panels(self, data, theme):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "projects.json"), encoding="utf-8") as f:
            projects = json.load(f)["private"]
        source = "JMP start\ncell:\n    MOV [cursor], AX ; save\n    PUSH AX\n    LDBA\n"
        return {
            "vm": render.tiles.tile_vm(self.mock_run, data, source, theme),
            "ml": render.tiles.tile_ml(self.mock_run, data, theme),
            "db": render.tiles.tile_db(data, theme),
            "exam": render.tiles.tile_exam(data, theme),
            "debug": render.tiles.tile_404(data, theme),
            "tor": render.tiles.tile_tor(data, theme),
            "week": render.tiles.strip_week(data, theme),
            "private": render.tiles.panel_private(projects, theme),
            "stats": render.tiles.panel_stats(data, theme),
            "seeds": render.tiles.panel_seeds(data, theme),
        }

    def test_panels_parse_with_and_without_data(self):
        for data in (self.DATA, {}):
            for theme in render.THEMES:
                for name, svg in self.panels(data, theme).items():
                    with self.subTest(name=name, theme=theme, live=bool(data)):
                        root = ET.fromstring(svg)
                        self.assertTrue(root.find(SVG + "title").text.strip())
                        self.assertLess(len(svg.encode("utf-8")), 20 * 1024)

    def test_status_reflects_ci(self):
        svgs = self.panels(self.DATA, "dark")
        self.assertIn("ci passing", svgs["vm"])
        self.assertIn("ci failing", svgs["ml"])
        self.assertIn("no ci yet", svgs["db"])
        self.assertIn("api 312 ms", svgs["exam"])

    def test_db_tile_follows_the_split_issue(self):
        self.assertIn("Row 8 is dropped", render.tiles.tile_db({"db_split": "open"}, "dark"))
        self.assertIn("instead of dropping row 8", render.tiles.tile_db({"db_split": "closed"}, "dark"))

    def test_week_strip_progress(self):
        svg = self.panels(self.DATA, "dark")["week"]
        self.assertIn("1 of 4 issues closed", svg)
        self.assertIn("private repository", svg)
        self.assertIn("&amp; &lt;friends&gt;", svg)


class AsciiPanelTest(MockRunTest):
    """The three README panels: well-formed, small, pinned to the grid, and fine with no live data."""

    def panels(self, data):
        import ascii
        for theme in render.THEMES:
            yield theme, "field", ascii.field_panel(self.mock_run, self.frames, self.int8_raw, theme)
            yield theme, "monitor", ascii.monitor_panel(data, theme)
            yield theme, "try", ascii.try_panel(data, theme)

    def test_well_formed_and_small(self):
        for data in (PanelTest.DATA, {}):
            for theme, name, svg in self.panels(data):
                with self.subTest(theme=theme, name=name, live=bool(data)):
                    root = ET.fromstring(svg)
                    self.assertTrue(root.find(SVG + "title").text.strip())
                    self.assertLess(len(svg.encode("utf-8")), MAX_SVG_BYTES)

    def test_every_string_is_pinned_to_the_grid(self):
        for theme, name, svg in self.panels(PanelTest.DATA):
            for text in ET.fromstring(svg).iter(SVG + "text"):
                with self.subTest(name=name):
                    self.assertIsNotNone(text.get("textLength"))

    def test_still_frame_shows_int8(self):
        import ascii
        svg = ascii.field_panel(self.mock_run, self.frames, self.int8_raw, "dark")
        css = ET.fromstring(svg).find(SVG + "style").text
        self.assertIn(".q{opacity:1;", css)
        self.assertIn("@media (prefers-reduced-motion:reduce){*{animation:none!important}}", css)

    def test_field_maps_vm_colours_to_glyphs(self):
        import ascii
        frame = bytearray(4096)
        frame[0] = 0xF4          # a flip on the top row wins over the pixel below it
        frame[64] = 0xB6
        frame[2 * 64 + 5] = 0x77
        rows = ascii.field_rows(bytes(frame))
        self.assertEqual(len(rows), 32)
        self.assertEqual(rows[0][0], ("@", "amber"))
        self.assertEqual(rows[1][5], ("o", "blue"))
        self.assertEqual(rows[5][9], (" ", None))


class BrandTest(MockRunTest):
    """The hero and the image cards."""

    def test_hero_and_cards(self):
        import brand
        for theme in render.THEMES:
            panels = {
                "hero": brand.hero(self.mock_run, self.frames, self.int8_raw, render.frame_png, theme),
                "invigil": brand.card_invigil(theme),
                "hidayah": brand.card_hidayah(theme),
                "vm": brand.card_vm(theme, "\n".join(["cell:", "    MOV [cursor], AX", "    LDB AX, [BX+0]"]),
                                    self.frames[-1], render.frame_png),
            }
            for name, svg in panels.items():
                with self.subTest(theme=theme, name=name):
                    root = ET.fromstring(svg)
                    self.assertTrue(root.find(SVG + "title").text.strip())
                    self.assertTrue(list(root.iter(SVG + "image")), "every panel shows a picture")
                    self.assertLess(len(svg.encode("utf-8")), MAX_SVG_BYTES)

    def test_activity_and_try(self):
        import pro
        field = render.brand.png_uri(render.frame_png(self.int8_raw, 1))
        for data in (PanelTest.DATA, {}):
            for theme in render.THEMES:
                for name, svg in (("activity", pro.activity(data, field, theme)), ("try", pro.try_it(data, field, theme))):
                    with self.subTest(name=name, theme=theme, live=bool(data)):
                        root = ET.fromstring(svg)
                        self.assertTrue(list(root.iter(SVG + "image")))
                        self.assertLess(len(svg.encode("utf-8")), MAX_SVG_BYTES)

    def test_frame_png_scales(self):
        import struct as st
        for scale in (2, 4, 6):
            png = render.frame_png(self.frames[0], scale)
            self.assertEqual(st.unpack(">II", png[16:24]), (64 * scale, 64 * scale))


class SeedTest(unittest.TestCase):
    def test_parses_form_body_and_title(self):
        import seed
        self.assertEqual(seed.parse_seed("seed", "### Seed\n\n42\n"), 42)
        self.assertEqual(seed.parse_seed("seed: 1,000", ""), 1000)
        self.assertEqual(seed.parse_seed("SEED 7", None), 7)
        self.assertEqual(seed.parse_seed("seed", "### Seed\n\n4294967295"), 2**32 - 1)

    def test_rejects_everything_else(self):
        import seed
        for title, body in [("seed", "### Seed\n\n0"), ("seed", "### Seed\n\n4294967296"),
                            ("seed: -1", ""), ("seed: 1e9", ""), ("seed: 42; rm -rf /", ""),
                            ("seed", "### Seed\n\n$(whoami)"), ("seed", "### Seed\n\n12345678901"),
                            ("hello", "42"), ("seed", "")]:
            with self.subTest(title=title, body=body):
                self.assertIsNone(seed.parse_seed(title, body))


if __name__ == "__main__":
    unittest.main()
