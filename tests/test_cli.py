import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from vpc.cli import main
from vpc.storage import MAX_BYTES, check_size, read_bytes, save

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "作業 folder"
        shutil.copytree(EXAMPLES, self.root)
        self.source = self.root / "slime.pasc"
        self.red = self.root / "fire.pasp"

    def invoke(self, *args, fails=False):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["--root", str(self.root), *map(str, args), "--json"])
        report = json.loads(out.getvalue())
        self.assertEqual(code, int(fails), report)
        self.assertEqual(report["status"], "error" if fails else "ok")
        return report

    def test_doctor(self):
        from vpc import __version__

        report = self.invoke("doctor")
        self.assertEqual(report["version"], __version__)
        self.assertTrue(report["rgba8_roundtrip"])
        with patch("vpc.cli.artwork_image", return_value=Image.new("RGBA", (2, 1))):
            failed = self.invoke("doctor", fails=True)
        self.assertIn("RGBA8 self-check failed", failed["errors"])

    def image(self, name):
        with Image.open(self.root / name) as image:
            return image.copy()

    def test_extract_link_embed(self):
        self.invoke("palette", "extract", self.source, "-o", "blue.pasp")
        self.invoke("validate", "blue.pasp")
        self.invoke("palette", "link", self.source, "blue.pasp", "-o", "nested/live.pasc")
        self.invoke("palette", "embed", "nested/live.pasc", "-o", "copy.pasc")
        self.assertEqual(
            json.loads(self.source.read_bytes()), json.loads((self.root / "copy.pasc").read_bytes())
        )
        for path in ("nested/live.pasc", "copy.pasc", "slime.pasc"):
            self.invoke("render", path, "-o", path + ".png")
        for path in ("nested/live.pasc", "copy.pasc"):
            self.assertEqual(
                self.image(path + ".png").tobytes(), self.image("slime.pasc.png").tobytes()
            )

    def test_shared_and_pinned(self):
        for name in ("a", "b", "fixed"):
            self.invoke(
                "palette",
                "link",
                self.source,
                self.red,
                "-o",
                name + ".pasc",
                *(["--pin"] if name == "fixed" else []),
            )
            self.invoke("render", name + ".pasc", "-o", name + ".png")
        snapshots = {p: p.read_bytes() for p in self.root.glob("*.pasc")}
        original = self.red.read_bytes()
        palette = json.loads(original)
        palette["colors"]["1"] = "#010203"
        self.red.write_text(json.dumps(palette))
        for name in ("a", "b"):
            self.invoke("render", name + ".pasc", "-o", name + "2.png")
            before, after = self.image(name + ".png"), self.image(name + "2.png")
            self.assertNotEqual(before.tobytes(), after.tobytes())
            for y, row in enumerate(json.loads(self.source.read_bytes())["layers"][0]["pixels"]):
                for x, symbol in enumerate(row):
                    expected = (1, 2, 3, 255) if symbol == "A" else before.getpixel((x, y))
                    self.assertEqual(after.getpixel((x, y)), expected)
        failure = self.invoke("validate", "fixed.pasc", fails=True)
        self.assertIn("SHA-256", failure["errors"][0])
        self.red.write_bytes(original)
        self.invoke("render", "fixed.pasc", "-o", "again.png")
        self.assertEqual(self.image("fixed.png").tobytes(), self.image("again.png").tobytes())
        for path, data in snapshots.items():
            self.assertEqual(data, path.read_bytes())

    def test_variant_and_preview(self):
        self.invoke("palette", "link", self.source, self.red, "-o", "override.pasc")
        path = self.root / "override.pasc"
        doc = json.loads(path.read_bytes())
        doc["palette_override"] = {"1": "#FFFFFF"}
        path.write_text(json.dumps(doc))
        original, colors = path.read_bytes(), self.red.read_bytes()
        self.invoke("render", path, "-o", "normal.png")
        self.invoke("render", path, "--palette", self.red, "-o", "variant.png")
        self.invoke("preview", path, "--palette", self.red, "--scale", 3, "-o", "preview.png")
        variant = self.image("variant.png")
        self.assertEqual(variant.size, (8, 8))
        self.assertEqual(self.image("normal.png").getpixel((3, 0)), (255, 255, 255, 255))
        self.assertEqual(variant.getpixel((3, 0)), (153, 27, 27, 255))
        self.assertEqual(
            variant.getchannel("A").tobytes(), self.image("normal.png").getchannel("A").tobytes()
        )
        self.assertEqual(
            self.image("preview.png").tobytes(),
            variant.resize((24, 24), Image.Resampling.NEAREST).tobytes(),
        )
        self.assertEqual((original, colors), (path.read_bytes(), self.red.read_bytes()))

    def test_batch_preflight_and_io_failure(self):
        variants = self.root / "variants"
        variants.mkdir()
        for i in range(4):
            shutil.copy(self.red, variants / f"{i}.pasp")
        target = self.root / "exports"
        args = ("render", self.source, "--palettes", variants, "--out-dir", target)
        bad = variants / "bad.pasp"
        bad.write_text('{"format":"PASP","version":"1.0","colors":{"1":"#ABCDEF"}}')
        self.invoke(*args, fails=True)
        self.assertFalse(target.exists())
        bad.unlink()
        target.mkdir()
        (target / "3.png").write_bytes(b"original")
        self.invoke(*args, fails=True)
        self.assertEqual(len(list(target.iterdir())), 1)
        real = os.replace

        def fail_second(src, dst):
            if dst.name == "1.png":
                raise OSError("full")
            real(src, dst)

        with patch("vpc.storage.os.replace", side_effect=fail_second):
            error = self.invoke(*args, "--force", fails=True)["errors"][0]
        self.assertIn("Completed", error)
        self.assertIn("Pending", error)
        self.assertEqual({p.name for p in target.iterdir()}, {"0.png", "3.png"})
        self.assertEqual((target / "3.png").read_bytes(), b"original")
        self.assertEqual(len(self.invoke(*args, "--force")["outputs"]), 4)

    def test_paths(self):
        doc = json.loads(self.source.read_bytes())
        del doc["palette"]
        for ref in (
            "missing.pasp",
            "../outside.pasp",
            str(self.red),
            "https://host/file",
            "//server/share/p",
        ):
            doc["palette_ref"] = ref
            self.source.write_text(json.dumps(doc))
            self.invoke("validate", self.source, fails=True)
        outside = self.root.parent / "outside.pasp"
        shutil.copy(self.red, outside)
        link = self.root / "link"
        external = self.root.parent / "other"
        external.mkdir()
        shutil.copy(self.red, external / "outside.pasp")
        try:
            link.symlink_to(external, target_is_directory=True)
        except OSError as exc:
            if getattr(exc, "winerror", None) != 1314:
                raise
            import _winapi

            _winapi.CreateJunction(str(external), str(link))
        self.assertTrue((link / "outside.pasp").is_file())
        doc["palette_ref"] = "link/outside.pasp"
        self.source.write_text(json.dumps(doc))
        error = self.invoke("validate", self.source, fails=True)
        self.assertIn("PATH_OUTSIDE_PROJECT", error["errors"][0])

    def test_limits_and_safe_save(self):
        check_size(4096, 1)
        check_size(4000, 2000, 2)
        for dims in [(4097, 1), (4000, 2001, 2)]:
            with self.assertRaises(ValueError):
                check_size(*dims)
        big = self.root / "large"
        with big.open("wb") as stream:
            stream.truncate(MAX_BYTES)
        self.assertEqual(len(read_bytes(big)), MAX_BYTES)
        with big.open("ab") as stream:
            stream.write(b"!")
        with self.assertRaises(ValueError):
            read_bytes(big)
        original = self.source.read_bytes()
        with (
            patch("vpc.storage.os.replace", side_effect=OSError("locked")),
            self.assertRaises(OSError),
        ):
            save(self.source, b"replacement", True)
        self.assertEqual(original, self.source.read_bytes())

    def test_force_protects_inputs_and_invalid_scale(self):
        original = self.source.read_bytes(), self.red.read_bytes()
        for target in (self.source, self.red):
            self.invoke(
                "render", self.source, "--palette", self.red, "-o", target, "--force", fails=True
            )
        self.assertEqual(original, (self.source.read_bytes(), self.red.read_bytes()))
        for scale in ("0", "-1", "1000"):
            self.invoke("preview", self.source, "--scale", scale, "-o", "bad.png", fails=True)
        self.assertFalse((self.root / "bad.png").exists())

    def test_png_round_trip(self):
        image = Image.new("RGBA", (32, 32))
        image.putdata([(i % 256, i // 256, 23, i % 255) for i in range(1024)])
        image.save(self.root / "image.png")
        self.invoke("import", "image.png", "-o", "image.pasc")
        self.invoke("validate", "image.pasc")
        self.invoke("render", "image.pasc", "-o", "result.png")
        self.assertEqual(self.image("result.png").tobytes(), image.tobytes())
