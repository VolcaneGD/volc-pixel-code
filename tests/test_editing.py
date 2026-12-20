import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from PIL import Image

from vpc.cli import main
from vpc.editing import edit


def artwork():
    return {
        "format": "PASC",
        "version": "1.0",
        "canvas": {"width": 32, "height": 32},
        "palette": {"0": "#00000000", "1": "#FF0000", "2": "#00FF00"},
        "layers": [
            {
                "name": "back",
                "visible": True,
                "encoding": "index-grid",
                "pixels": [[1] * 32 for _ in range(32)],
            },
            {
                "name": "front",
                "visible": True,
                "encoding": "char-grid",
                "pixels": ["." * 32] * 32,
                "symbols": {".": 0, "R": 1, "G": 2},
            },
        ],
    }


class EditingTests(unittest.TestCase):
    def test_009_cli_region_and_mask(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "before.pasc"
            doc = artwork()
            source.write_text(json.dumps(doc))
            original = source.read_bytes()
            op = root / "op.json"
            op.write_text(
                json.dumps(
                    {
                        "operation": "circle",
                        "layer": "front",
                        "region": [8, 8, 9, 9],
                        "center": [12, 12],
                        "radius": 4,
                        "fill": "G",
                        "outline": 2,
                    }
                )
            )

            def run(*args, code=0):
                out = StringIO()
                with redirect_stdout(out):
                    result = main(["--root", folder, *args, "--json"])
                self.assertEqual(result, code, out.getvalue())
                return json.loads(out.getvalue())

            report = run("draw", "before.pasc", "op.json", "-o", "after.pasc")
            after = json.loads((root / "after.pasc").read_bytes())
            self.assertEqual(after["layers"][0], doc["layers"][0])
            coords = []
            for y, row in enumerate(after["layers"][1]["pixels"]):
                for x, ch in enumerate(row):
                    if ch != ".":
                        self.assertTrue(8 <= x <= 16 and 8 <= y <= 16)
                        self.assertEqual(ch, "G")
                        coords.append([x, y])
            self.assertIn([12, 12], coords)
            self.assertEqual(report["coordinates"], coords)
            diff = run("diff", "before.pasc", "after.pasc", "-o", "mask.png")
            self.assertEqual(diff["changed_count"], len(coords))
            with Image.open(root / "mask.png") as mask:
                self.assertEqual(mask.getpixel((12, 12)), (255, 0, 0, 255))
                self.assertEqual(mask.getpixel((7, 8)), (0, 0, 0, 0))
            self.assertEqual(run("analyze", "after.pasc")["color_count"], 2)
            op.write_text(
                '{"operation":"point","layer":"front","region":[1,1,2,2],"at":[0,0],"fill":1}'
            )
            run("edit", "before.pasc", "op.json", "-o", "bad.pasc", code=1)
            self.assertFalse((root / "bad.pasc").exists())
            self.assertEqual(source.read_bytes(), original)

    def test_grid_transforms(self):
        doc = artwork()

        def apply(kind, **options):
            nonlocal doc
            doc, count = edit(
                doc,
                doc["palette"],
                dict(operation=kind, layer="back", region=[2, 3, 5, 5], **options),
            )
            self.assertGreater(count, 0)
            return doc["layers"][0]["pixels"]

        self.assertEqual(apply("point", at=[2, 3], fill=2, mirror="x")[3][6], 2)
        self.assertEqual(apply("flip", axis="y")[7][2], 2)
        self.assertEqual(apply("rotate", degrees=90)[3][2], 2)
        self.assertEqual(apply("move", offset=[1, 0], fill=1)[3][3], 2)
        self.assertEqual(apply("replace", fill=0, **{"from": 2})[3][3], 0)
        self.assertEqual(apply("flood", at=[4, 4], fill=2)[4][4], 2)
        self.assertEqual(doc["layers"][0]["pixels"][4][1], 1)

    def test_primitives_and_rejections(self):
        doc = artwork()
        for kind, options in [
            ("line", {"points": [[0, 0], [2, 2]]}),
            ("rectangle", {"box": [0, 0, 4, 4]}),
            ("ellipse", {"box": [0, 0, 4, 4]}),
            ("polygon", {"points": [[0, 0], [2, 2], [0, 3]]}),
        ]:
            op = dict(operation=kind, layer="front", fill="G", **options)
            a, count = edit(doc, doc["palette"], op)
            self.assertGreater(count, 0)
            self.assertEqual((a, count), edit(doc, doc["palette"], op))
        for override in (
            {"operation": "exec"},
            {"layer": "none"},
            {"fill": True},
            {"at": [3.5, 2]},
            {"region": [0, 0, -1, 3]},
            {"fill": 99},
            {"typo": 0},
        ):
            op = dict(operation="point", at=[0, 0], layer="front", fill=2)
            with self.assertRaises(ValueError):
                edit(doc, doc["palette"], op | override)
        self.assertEqual(doc, artwork())

    def test_rebase_external_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            doc = artwork()
            colors = doc.pop("palette")
            (root / "colors.pasp").write_text(
                json.dumps(dict(format="PASP", version="1.0", colors=colors))
            )
            doc["palette_ref"] = "colors.pasp"
            (root / "in.pasc").write_text(json.dumps(doc))
            (root / "op.json").write_text(
                '{"operation":"point","layer":"front","at":[0,1],"fill":2}'
            )
            with redirect_stdout(StringIO()):
                self.assertEqual(
                    main(["--root", folder, "edit", "in.pasc", "op.json", "-o", "sub/out.pasc"]), 0
                )
                self.assertEqual(main(["--root", folder, "validate", "sub/out.pasc"]), 0)
