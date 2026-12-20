import unittest
from pathlib import Path

from PIL import Image

from vpc.cli import artwork_image, load_artwork
from vpc.studio import WEB


class IconTests(unittest.TestCase):
    def test_flame_matches_source(self):
        root = Path(__file__).resolve().parents[1]
        doc, colors = load_artwork(root, root / "examples/flame.pasc", set())
        art = artwork_image(doc, colors)
        self.assertEqual(art.size, (16, 16))
        self.assertEqual(set(art.getchannel("A").tobytes()), {0, 255})
        with Image.open(WEB / "flame.png") as icon:
            self.assertEqual(icon.size, art.size)
            self.assertEqual(icon.convert("RGBA").tobytes(), art.tobytes())
