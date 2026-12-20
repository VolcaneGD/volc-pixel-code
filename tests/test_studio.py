"""HTTP and snapshot tests for the local Studio."""

import base64
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from vpc.studio import create_server


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "art.pasc"
        self.doc = {
            "format": "PASC",
            "version": "1.0",
            "name": "art",
            "canvas": {"width": 2, "height": 1},
            "palette": {"0": "#00000000", "1": "#FF0000FF", "2": "#00FF00FF"},
            "layers": [
                {
                    "name": "base",
                    "visible": True,
                    "encoding": "char-grid",
                    "symbols": {".": 0, "r": 1},
                    "pixels": [".r"],
                },
                {"name": "hidden", "visible": False, "encoding": "index-grid", "pixels": [[0, 0]]},
            ],
        }
        self.write(self.source, self.doc)
        self.variant = self.root / "alt.pasp"
        self.write(
            self.variant,
            {
                "format": "PASP",
                "version": "1.0",
                "colors": {"0": "#00000000", "1": "#0000FFFF", "2": "#FFFFFFFF"},
            },
        )
        self.server = create_server(self.root, self.source)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)
        self.url = urlsplit(self.server.url)
        _, self.loaded = self.call({"action": "load"})

    def stop(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def call(self, data, headers=None, path=None):
        connection = http.client.HTTPConnection(self.url.hostname, self.url.port, timeout=5)
        try:
            connection.request(
                "POST",
                path or self.url.path + "api",
                json.dumps(data),
                headers or {"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def request(self, action, **kwargs):
        return self.call({"action": action, "revision": self.loaded["revision"], **kwargs})

    def test_preview_and_save_variant(self):
        self.assertEqual(self.loaded["palettes"], ["alt.pasp"])
        status, preview = self.request("preview", points=[[0, 0, 0, "2"]], palette="alt.pasp")
        self.assertEqual(status, 200)
        self.assertEqual(base64.b64decode(preview["rgba"]), bytes.fromhex("FFFFFFFF0000FFFF"))
        self.assertEqual(json.loads(self.source.read_text()), self.doc)
        status, saved = self.request("save", points=[[0, 0, 0, "2"]], palette="alt.pasp")
        self.assertEqual(status, 200)
        doc = json.loads(self.source.read_text())
        self.assertEqual(doc["palette"]["1"], "#0000FFFF")
        self.assertEqual(doc["layers"][0]["encoding"], "index-grid")
        self.assertEqual(saved["rgba"], preview["rgba"])
        self.assertNotEqual(saved["revision"], self.loaded["revision"])
        self.assertEqual(self.request("preview")[0], 409)
        self.assertTrue(self.request("poll")[1]["changed"])

    def test_external_palette_change_and_copy(self):
        self.write(
            self.variant,
            {
                "format": "PASP",
                "version": "1.0",
                "colors": {"0": "#00000000", "1": "#111111FF", "2": "#FFFFFFFF"},
            },
        )
        self.assertTrue(self.request("poll")[1]["changed"])
        status, preview = self.request("preview", palette="alt.pasp")
        self.assertEqual(status, 200)
        self.assertEqual(preview["colors"]["1"], "#0000FFFF")
        self.assertEqual(self.request("save")[0], 409)
        status, copied = self.request("saveAs", name="copy.pasc", palette="alt.pasp")
        self.assertEqual(status, 200)
        self.assertEqual(copied["name"], "copy.pasc")
        self.assertEqual(copied["rgba"], preview["rgba"])
        self.assertEqual(json.loads(self.source.read_text()), self.doc)

    def test_copy_protects_existing_and_paths(self):
        for name in ("../bad.pasc", r"..\bad.pasc", "C:bad.pasc", "bad.txt", "CON.pasc"):
            with self.subTest(name=name):
                self.assertEqual(self.request("saveAs", name=name)[0], 400)
        self.assertEqual(self.request("saveAs", name="art.pasc")[0], 409)

    def test_invalid_points_and_security(self):
        for points in (
            [[0, -1, 0, "1"]],
            [[True, 0, 0, "1"]],
            [[0, 0, 0, "999"]],
            [[4, 0, 0, "1"]],
        ):
            self.assertEqual(self.request("preview", points=points)[0], 400)
        self.assertEqual(self.request("preview", palette="../alt.pasp")[0], 400)
        headers = {"Content-Type": "application/json", "Origin": "https://evil.example"}
        self.assertEqual(self.call({"action": "load"}, headers)[0], 403)
        headers = {"Content-Type": "application/json", "Host": "evil.example"}
        self.assertEqual(self.call({"action": "load"}, headers)[0], 403)
        self.assertEqual(self.call({"action": "load"}, {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.call({"action": "load"}, path="/api")[0], 403)

    def test_reload_and_linked_palette_conflict(self):
        doc = dict(self.doc)
        doc.pop("palette")
        doc["palette_ref"] = "alt.pasp"
        self.write(self.source, doc)
        status, loaded = self.call({"action": "load"})
        self.assertEqual(status, 200)
        self.loaded = loaded
        self.variant.unlink()
        self.assertEqual(self.request("save")[0], 409)
        status, copied = self.request("saveAs", name="copy.pasc")
        self.assertEqual(status, 200)
        self.assertEqual(copied["rgba"], loaded["rgba"])
        saved = json.loads((self.root / "copy.pasc").read_text())
        self.assertIn("palette", saved)
        self.assertNotIn("palette_ref", saved)
