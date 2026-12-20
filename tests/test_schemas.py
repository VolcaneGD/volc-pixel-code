import json
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class SchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pasc = load("vpc/schemas/pasc.schema.json")
        pasp = load("vpc/schemas/pasp.schema.json")
        Draft202012Validator.check_schema(pasc)
        Draft202012Validator.check_schema(pasp)
        cls.document = Draft202012Validator(pasc)
        cls.palette = Draft202012Validator(pasp)

    def test_examples_and_equivalent_grids(self):
        char = load("examples/slime.pasc")
        index = load("examples/slime-index.pasc")
        self.document.validate(char)
        self.document.validate(index)
        self.palette.validate(load("examples/fire.pasp"))
        layer = char["layers"][0]
        decoded = [[layer["symbols"][c] for c in row] for row in layer["pixels"]]
        self.assertEqual(decoded, index["layers"][0]["pixels"])
        self.assertEqual(len(decoded), char["canvas"]["height"])
        for row in decoded:
            self.assertEqual(len(row), char["canvas"]["width"])

    def test_reject_invalid_documents(self):
        original = load("examples/slime.pasc")
        for key, value in [
            ("version", "2.0"),
            ("format", "PASP"),
            ("extra", 1),
            ("palette_ref", "fire.pasp"),
            ("palette_override", {}),
            ("palette_sha256", "a" * 64),
            ("palette", {"01": "#FFFFFF"}),
            ("palette", {"0": "#GGGGGG"}),
        ]:
            with self.subTest(key=key, value=value):
                doc = deepcopy(original)
                doc[key] = value
                self.assertFalse(self.document.is_valid(doc))

    def test_external_palette_and_metadata(self):
        doc = load("examples/slime.pasc")
        del doc["palette"]
        doc.update(
            palette_ref="fire.pasp",
            palette_sha256="a" * 64,
            palette_override={"1": "#123456"},
            metadata={"note": "sample"},
        )
        self.document.validate(doc)
        doc["palette_sha256"] = "A" * 64
        self.assertFalse(self.document.is_valid(doc))

    def test_layer_encodings(self):
        doc = load("examples/slime.pasc")
        layer = doc["layers"][0]
        del layer["symbols"]
        self.assertFalse(self.document.is_valid(doc))
        layer.update(encoding="index-grid", pixels=[[0]], symbols={".": 0})
        self.assertFalse(self.document.is_valid(doc))
        del layer["symbols"]
        layer["pixels"] = [[-1]]
        self.assertFalse(self.document.is_valid(doc))

    def test_palette_version_and_keys(self):
        doc = load("examples/fire.pasp")
        doc["version"] = 1
        self.assertFalse(self.palette.is_valid(doc))
        doc["version"] = "1.0"
        doc["colors"] = {"-1": "#FFFFFF"}
        self.assertFalse(self.palette.is_valid(doc))


if __name__ == "__main__":
    unittest.main()
