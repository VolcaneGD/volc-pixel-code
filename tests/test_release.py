import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from tools.build_release import build, inspect_licenses, verify_bundle


class LicenseTests(unittest.TestCase):
    def test_missing_and_present_documents(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            wheel = root / "demo-1-py3-none-any.whl"
            with ZipFile(wheel, "w") as archive:
                archive.writestr(
                    "demo-1.dist-info/METADATA",
                    "Name: demo\nVersion: 1\nLicense-Expression: MIT\nLicense-File: LICENSE\n",
                )
            with self.assertRaisesRegex(ValueError, "Missing license document"):
                inspect_licenses(root)
            with ZipFile(wheel, "a") as archive:
                archive.writestr("demo-1.dist-info/licenses/LICENSE", "fixture")
            (record,) = inspect_licenses(root)
            self.assertEqual(record["license"], "MIT")
            self.assertIn("demo-1.dist-info/licenses/LICENSE", record["documents"])


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        # Isolate bundle validation. CI additionally verifies the real wheel.
        verify = patch("tools.build_release.verify", return_value="1.0")
        verify.start()
        self.addCleanup(verify.stop)
        self.wheel = root / "volc_pixel_code-1.0-py3-none-any.whl"
        self.wheel.write_bytes(b"original")
        self.bundle = build(root, root / "dist")

    def rewrite(self, name, data):
        with ZipFile(self.bundle) as archive:
            files = {key: archive.read(key) for key in archive.namelist()}
        files[name] = data
        with ZipFile(self.bundle, "w") as archive:
            for key, value in files.items():
                archive.writestr(key, value)

    def test_same_name_different_wheel(self):
        verify_bundle(self.bundle, self.wheel)
        self.wheel.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "manifest mismatch"):
            verify_bundle(self.bundle, self.wheel)

    def test_unexpected_path(self):
        self.rewrite("../unexpected", b"")
        with self.assertRaisesRegex(ValueError, "unexpected bundle"):
            verify_bundle(self.bundle, self.wheel)

    def test_changed_asset(self):
        self.rewrite("examples/dew.pasc", b"{}")
        with self.assertRaisesRegex(ValueError, "asset mismatch"):
            verify_bundle(self.bundle, self.wheel)

    def test_wrong_version(self):
        with ZipFile(self.bundle) as archive:
            manifest = json.loads(archive.read("manifest.json"))
        manifest["version"] = "2.0"
        self.rewrite("manifest.json", json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "manifest mismatch"):
            verify_bundle(self.bundle, self.wheel)
