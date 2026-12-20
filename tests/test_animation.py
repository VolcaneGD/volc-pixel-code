import json
import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from vpc.animation import export_animation, export_tile

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class AnimationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("dew.pasc", "smiling.pasc", "dew.animation.json"):
            shutil.copy(EXAMPLES / name, self.root / name)
        self.source = self.root / "dew.animation.json"

    def test_sheet_sequence_and_anchors(self):
        sheet = export_animation(self.root, self.source, Path("sheet.png"), "sheet")
        sequence = export_animation(self.root, self.source, Path("frames"), "sequence")
        self.assertEqual(sheet["frames"][1]["position"], [16, 0])
        self.assertEqual(sheet["frames"][1]["anchor"], [8, 14])
        with Image.open(self.root / "sheet.png") as image:
            self.assertEqual(image.size, (32, 16))
            for i, output in enumerate(sequence["outputs"]):
                with Image.open(output) as frame:
                    self.assertEqual(
                        image.crop((16 * i, 0, 16 * (i + 1), 16)).tobytes(), frame.tobytes()
                    )

    def test_timing_and_transparency(self):
        for kind in ("gif", "apng"):
            export_animation(self.root, self.source, Path(f"out.{kind}"), kind)
            with Image.open(self.root / f"out.{kind}") as image:
                self.assertEqual(image.n_frames, 2)
                for index, duration in enumerate((120, 230)):
                    image.seek(index)
                    self.assertAlmostEqual(image.info["duration"], duration, delta=1)
                    self.assertEqual(image.convert("RGBA").getpixel((0, 0))[3], 0)
                self.assertEqual(image.info["loop"], 0)

    def test_tile_and_boundary(self):
        report = export_tile(self.root, Path("dew.pasc"), Path("tile.png"), 3)
        self.assertEqual(report["size"], [48, 48])
        with Image.open(self.root / "tile.png") as image:
            tile = image.crop((0, 0, 16, 16)).tobytes()
            for y in range(3):
                for x in range(3):
                    self.assertEqual(
                        image.crop((x * 16, y * 16, (x + 1) * 16, (y + 1) * 16)).tobytes(), tile
                    )
        self.assertTrue(report["boundary"]["matching_edges"])

    def test_gif_rounding_and_no_loop(self):
        doc = json.loads(self.source.read_text(encoding="utf-8"))
        doc["loop"] = False
        doc["frames"][0]["duration_ms"] = 125
        self.source.write_text(json.dumps(doc), encoding="utf-8")
        report = export_animation(self.root, self.source, Path("once.gif"), "gif")
        self.assertEqual(report["encoded_duration_ms"], [130, 230])
        self.assertTrue(report["warnings"])
        with Image.open(self.root / "once.gif") as image:
            self.assertNotIn("loop", image.info)

    def test_tile_reports_seam_mismatch(self):
        doc = json.loads((self.root / "dew.pasc").read_text(encoding="utf-8"))
        doc["layers"][0]["pixels"][0] = "o..............."
        (self.root / "edge.pasc").write_text(json.dumps(doc), encoding="utf-8")
        report = export_tile(self.root, Path("edge.pasc"), Path("tile.png"), 2)
        self.assertFalse(report["boundary"]["matching_edges"])
        self.assertGreater(report["boundary"]["left_right_mismatches"], 0)

    def test_preflight_and_protection(self):
        directory = self.root / "frames"
        directory.mkdir()
        (directory / "frame_001.png").write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            export_animation(self.root, self.source, directory, "sequence")
        self.assertFalse((directory / "frame_000.png").exists())
        for path in (self.source, self.root / "dew.pasc", self.root / "smiling.pasc"):
            with self.assertRaises(ValueError):
                export_animation(self.root, self.source, path, "sheet", True)
        with self.assertRaises(ValueError):
            export_tile(self.root, Path("dew.pasc"), Path("dew.pasc"), 2, True)

    def test_invalid_frames_and_limits(self):
        doc = json.loads(self.source.read_text(encoding="utf-8"))
        for field, value in (
            ("duration_ms", 0),
            ("anchor", [16, 0]),
            ("source", "../outside.pasc"),
        ):
            original = doc["frames"][0][field]
            doc["frames"][0][field] = value
            self.source.write_text(json.dumps(doc), encoding="utf-8")
            with self.assertRaises(ValueError):
                export_animation(self.root, self.source, Path("bad.png"), "sheet")
            self.assertFalse((self.root / "bad.png").exists())
            doc["frames"][0][field] = original
        with self.assertRaises(ValueError):
            export_tile(self.root, Path("dew.pasc"), Path("bad.png"), 256)
