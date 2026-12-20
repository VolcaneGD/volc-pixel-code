import io
import struct
import unittest
import zlib

from PIL import Image

from vpc.pixels import import_png, png_bytes, render


class PixelTests(unittest.TestCase):
    def test_002_round_trip(self):
        image = Image.new("RGBA", (4, 2))
        image.putdata(
            [
                (123, 45, 67, 0),
                (1, 2, 3, 128),
                (255, 0, 50, 255),
                (0, 0, 0, 0),
                (123, 45, 67, 0),
                (4, 5, 6, 1),
                (8, 9, 10, 254),
                (255, 255, 255, 255),
            ]
        )
        doc = import_png(png_bytes(image))
        self.assertEqual(doc["format"], "PASC")
        self.assertEqual(doc["version"], "1.0")
        self.assertEqual(doc["layers"][0]["pixels"][0][0], doc["layers"][0]["pixels"][1][0])
        result = render(
            **doc["canvas"], layers=[doc["layers"][0]["pixels"]], palette=doc["palette"]
        )
        self.assertEqual(result.size, image.size)
        self.assertEqual(result.tobytes(), image.tobytes())

    def test_003_repeatable(self):
        args = (2, 1, [[[0, 1]], [[1, 0]]], {"0": "#ABCDEF00", "1": "#11223380"})
        self.assertEqual(render(*args).tobytes(), render(*args).tobytes())

    def test_014_composition(self):
        palette = {"0": "#FF0000", "1": "#0000FF80", "2": "#12345600"}
        red, blue, clear = [[0]], [[1]], [[2]]
        self.assertEqual(render(1, 1, [red, blue], palette).getpixel((0, 0)), (127, 0, 128, 255))
        self.assertEqual(render(1, 1, [blue, red], palette).getpixel((0, 0)), (255, 0, 0, 255))
        self.assertEqual(render(1, 1, [red, clear], palette).getpixel((0, 0)), (255, 0, 0, 255))
        self.assertEqual(render(1, 1, [clear], palette).getpixel((0, 0)), (18, 52, 86, 0))
        palette["0"] = "#FF000080"
        self.assertEqual(render(1, 1, [red, blue], palette).getpixel((0, 0)), (85, 0, 170, 192))

    def test_invalid_inputs(self):
        for args in [
            (0, 1, [[[0]]], {"0": "#000000"}),
            (4097, 1, [], {}),
            (1, 1, [[[True]]], {"0": "#000000"}),
            (1, 1, [[[2]]], {"0": "#000000"}),
            (2, 1, [[[0]]], {"0": "#000000"}),
            (1, 1, [[[0]]], {"00": "#000000"}),
            (1, 1, [[[0]]], {"0": "#GG0000"}),
            (4000, 4000, [[], []], {}),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                render(*args)
        for data in [b"", b"not png", png_bytes(Image.new("RGBA", (1, 1)))[:-5]]:
            with self.assertRaises(ValueError):
                import_png(data)
        out = io.BytesIO()
        Image.new("RGB", (1, 1)).save(out, format="PNG")
        with self.assertRaises(ValueError):
            import_png(out.getvalue())
        with self.assertRaises(ValueError):
            png_bytes(Image.new("RGB", (1, 1)))

    def test_reject_apng_and_oversize_header(self):
        data = png_bytes(Image.new("RGBA", (1, 1)))
        payload = b"acTL" + struct.pack(">II", 1, 0)
        chunk = struct.pack(">I", 8) + payload + struct.pack(">I", zlib.crc32(payload))
        with self.assertRaises(ValueError):
            import_png(data[:33] + chunk + data[33:])
        with self.assertRaises(ValueError):
            import_png(data[:16] + struct.pack(">II", 4097, 1) + data[24:])


if __name__ == "__main__":
    unittest.main()
