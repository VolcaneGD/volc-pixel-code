import unittest

from PIL import Image

from vpc.analysis import REPORT_LIMIT, analyze, difference


class AnalysisTests(unittest.TestCase):
    def test_analysis_counts_bounds_and_symmetry(self):
        image = Image.new("RGBA", (3, 2))
        image.putpixel((0, 0), (255, 0, 0, 128))
        image.putpixel((2, 0), (255, 0, 0, 128))
        result = analyze(image)
        self.assertEqual(result["color_count"], 2)
        self.assertIn({"rgba": "#FF000080", "count": 2}, result["colors"])
        self.assertEqual(result["alpha"], {"transparent": 4, "opaque": 0, "partial": 2})
        self.assertEqual(result["content_bbox"], [0, 0, 3, 1])
        self.assertEqual(result["isolated_pixels"], [[0, 0], [2, 0]])
        self.assertTrue(result["x_symmetric"])
        self.assertFalse(result["y_symmetric"])

    def test_neighbor_and_empty_content(self):
        image = Image.new("RGBA", (2, 2))
        self.assertIsNone(analyze(image)["content_bbox"])
        image.putpixel((0, 0), (1, 2, 3, 255))
        image.putpixel((1, 1), (1, 2, 3, 255))
        self.assertEqual(analyze(image)["isolated_count"], 0)

    def test_difference_includes_invisible_rgb(self):
        before = Image.new("RGBA", (2, 2))
        after = before.copy()
        after.putpixel((1, 0), (1, 0, 0, 0))
        report, mask = difference(before, after)
        self.assertEqual(report, {"changed_count": 1, "coordinates": [[1, 0]], "truncated": False})
        self.assertEqual(mask.getpixel((1, 0)), (255, 0, 0, 255))
        self.assertEqual(mask.getpixel((0, 0)), (0, 0, 0, 0))

    def test_report_limits_preserve_counts(self):
        before = Image.new("RGBA", (REPORT_LIMIT + 1, 1))
        after = Image.new("RGBA", before.size, (1, 2, 3, 255))
        report, _ = difference(before, after)
        self.assertEqual(report["changed_count"], REPORT_LIMIT + 1)
        self.assertEqual(len(report["coordinates"]), REPORT_LIMIT)
        self.assertTrue(report["truncated"])

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            analyze(Image.new("RGB", (1, 1)))
        with self.assertRaises(ValueError):
            difference(Image.new("RGBA", (1, 1)), Image.new("RGBA", (2, 1)))
