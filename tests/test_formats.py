import unittest
from pathlib import Path

from vpc.formats import decode, encode, grids
from vpc.pixels import render

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class FormatTests(unittest.TestCase):
    def test_hidden_layers(self):
        doc = decode((EXAMPLES / "slime.pasc").read_bytes(), "PASC")
        doc["layers"][0]["visible"] = False
        image = render(8, 8, grids(doc, doc["palette"]), doc["palette"])
        self.assertEqual(image.tobytes(), bytes(8 * 8 * 4))

    def test_roundtrip_both_encodings(self):
        results = []
        for filename in ("slime.pasc", "slime-index.pasc"):
            doc = decode((EXAMPLES / filename).read_bytes(), "PASC")
            reloaded = decode(encode(doc), "PASC")
            self.assertEqual(doc, reloaded)
            results.append(grids(reloaded, doc["palette"]))
        self.assertEqual(results[0], results[1])

    def test_semantic_errors_report_location(self):
        doc = decode((EXAMPLES / "slime.pasc").read_bytes(), "PASC")
        layer = doc["layers"][0]
        layer["visible"] = False
        for bad, message in [("..", "y=0"), (".Z......", "x=1 y=0")]:
            layer["pixels"][0] = bad
            with self.assertRaisesRegex(ValueError, message):
                grids(doc, doc["palette"])

    def test_reject_unknown_versions_duplicates_and_expressions(self):
        source = (EXAMPLES / "slime.pasc").read_bytes()
        for version in ("0.9", "2.0"):
            doc = decode(source, "PASC")
            doc["version"] = version
            with self.assertRaisesRegex(ValueError, "UNSUPPORTED_VERSION"):
                encode(doc)
        for data in (b'{"x":1,"x":2}', b'{"x": run()}', b'{"x": NaN}', b"\xff"):
            with self.assertRaises(ValueError):
                decode(data, "PASC")
        self.assertEqual(source, (EXAMPLES / "slime.pasc").read_bytes())
