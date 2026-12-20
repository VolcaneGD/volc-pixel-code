"""Grid normalization and estimated layer partition acceptance tests."""

import unittest

from PIL import Image

from vpc.formats import grids
from vpc.normalize import decompose, normalize
from vpc.pixels import import_png, png_bytes, render


def rendered(doc):
    palette = doc["palette"]
    return render(doc["canvas"]["width"], doc["canvas"]["height"], grids(doc, palette), palette)


class NormalizeTests(unittest.TestCase):
    def test_irregular_sixteen_by_sixteen(self):
        palette = [(0, 0, 0, 0)] + [(i * 30, 20, 200, 255) for i in range(1, 8)]
        image = Image.new("RGBA", (81, 79))
        for y in range(16):
            for x in range(16):
                color = palette[(x + y * 3) % 8]
                image.paste(
                    color, (x * 81 // 16, y * 79 // 16, (x + 1) * 81 // 16, (y + 1) * 79 // 16)
                )
        source = png_bytes(image)
        original = bytes(source)
        doc, report = normalize(source, 16, 16, 8, grid=5)
        result = rendered(doc)
        self.assertEqual(result.size, (16, 16))
        self.assertLessEqual(len(doc["palette"]), 8)
        self.assertEqual(source, original)
        self.assertTrue(report["candidates"])
        self.assertEqual(report["grid_size"], 5)
        _, automatic = normalize(source, 16, 16, 8)
        self.assertIn("confidence", automatic)

    def test_low_confidence_and_limits(self):
        source = png_bytes(Image.new("RGBA", (12, 12), (12, 34, 56, 255)))
        _, report = normalize(source, 4, 4, 2)
        self.assertTrue(report["warnings"])
        for args in ((0, 4, 2), (4, 4, 0), (4, 4, 257), (4, 4, 2, 0)):
            with self.assertRaises(ValueError):
                normalize(source, *args)
        with self.assertRaises(ValueError):
            normalize(b"invalid", 4, 4, 2)

    def test_grid_estimate_and_color_reduction(self):
        image = Image.new("RGBA", (48, 48))
        for y in range(12):
            for x in range(12):
                image.paste(
                    (x * 20, y * 20, (x * y) % 256, 255), (x * 4, y * 4, x * 4 + 4, y * 4 + 4)
                )
        doc, report = normalize(png_bytes(image), 12, 12, 8)
        self.assertEqual(report["grid_size"], 4)
        self.assertGreaterEqual(report["confidence"], 0.75)
        self.assertLessEqual(len(doc["palette"]), 8)

    def test_decomposition_preserves_rgba(self):
        image = Image.new("RGBA", (5, 5), (23, 45, 67, 0))
        image.paste((80, 100, 120, 128), (1, 1, 4, 4))
        doc = import_png(png_bytes(image))
        result, report = decompose(doc, doc["palette"])
        self.assertTrue(report["estimated"])
        self.assertEqual(len(result["layers"]), 3)
        self.assertEqual(rendered(result).tobytes(), image.tobytes())
        self.assertEqual(report["layer_cells"]["interior"], 1)
        self.assertEqual(rendered(doc).tobytes(), image.tobytes())


if __name__ == "__main__":
    unittest.main()
