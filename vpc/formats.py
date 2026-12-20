"""PASC/PASP parsing, palette resolution and semantic validation."""

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

from .storage import MAX_BYTES, check_size, read_bytes, reference


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"INVALID_FORMAT: duplicate key {key!r}")
        result[key] = value
    return result


def invalid_number(value):
    raise ValueError(f"INVALID_FORMAT: {value}")


@lru_cache(maxsize=2)
def validator(kind):
    path = Path(__file__).parent / "schemas" / f"{kind.lower()}.schema.json"
    return Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


def validate_shape(doc, kind):
    if kind not in ("PASC", "PASP") or not isinstance(doc, dict) or doc.get("format") != kind:
        raise ValueError(f"INVALID_FORMAT: expected {kind}")
    if doc.get("version") != "1.0":
        raise ValueError("UNSUPPORTED_VERSION: expected 1.0")
    error = next(validator(kind).iter_errors(doc), None)
    if error:
        raise ValueError(f"INVALID_FORMAT: {error.json_path}: {error.message[:200]}")
    if kind == "PASC":
        canvas = doc["canvas"]
        check_size(canvas["width"], canvas["height"], len(doc["layers"]))


def parse_json(data):
    return json.loads(
        data.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=invalid_number
    )


def decode(data, kind):
    doc = parse_json(data)
    validate_shape(doc, kind)
    return doc


def encode(doc):
    validate_shape(doc, doc["format"])
    data = (
        json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()
    if len(data) > MAX_BYTES:
        raise ValueError("LIMIT_EXCEEDED: encoded document exceeds 64 MiB")
    return data


def palette_file(path, expected=None):
    data = read_bytes(path)
    digest = hashlib.sha256(data).hexdigest()
    if expected is not None and digest != expected:
        raise ValueError(f"PALETTE_INCOMPATIBLE: SHA-256 mismatch: {path}")
    return decode(data, "PASP")["colors"], digest


def resolve_palette(doc, root, source):
    if "palette" in doc:
        return doc["palette"]
    path = reference(root, source.parent, doc["palette_ref"])
    colors, _ = palette_file(path, doc.get("palette_sha256"))
    overrides = doc.get("palette_override", {})
    if not colors.keys() >= overrides.keys():
        raise ValueError("UNKNOWN_COLOR_ID: override refers to a missing color")
    return colors | overrides


def grids(doc, colors):
    """Validate hidden layers too, then return only visible numeric grids."""
    width, height = doc["canvas"]["width"], doc["canvas"]["height"]
    visible = []
    for index, layer in enumerate(doc["layers"]):
        rows = layer["pixels"]
        label = f"layers[{index}]"
        if len(rows) != height:
            raise ValueError(f"DIMENSION_MISMATCH: {label} expected {height} rows")
        symbols = layer.get("symbols")
        grid = []
        for y, row in enumerate(rows):
            if len(row) != width:
                raise ValueError(f"DIMENSION_MISMATCH: {label} y={y} expected {width} cells")
            line = []
            for x, cell in enumerate(row):
                color = symbols.get(cell) if symbols is not None else cell
                if type(color) is not int or str(color) not in colors:
                    raise ValueError(f"UNKNOWN_COLOR_ID: {label} x={x} y={y} cell={cell!r}")
                line.append(color)
            grid.append(line)
        if layer["visible"]:
            visible.append(grid)
    return visible
