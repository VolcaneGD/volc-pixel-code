"""Explicit, estimated grid normalization and reversible layer partitioning."""

import io
import struct
from collections import Counter

from PIL import Image

from .formats import grids, validate_shape
from .pixels import _png_preflight, render
from .storage import check_size


def _axis_edges(image):
    pixels = image.load()
    width, height = image.size
    xs, ys = Counter(), Counter()
    for y in range(height):
        for x in range(width):
            if x and pixels[x, y] != pixels[x - 1, y]:
                xs[x] += 1
            if y and pixels[x, y] != pixels[x, y - 1]:
                ys[y] += 1
    return xs, ys


def _offset_score(edges, size):
    counts = Counter()
    for position, count in edges.items():
        counts[position % size] += count
    if not counts:
        return 0, 0.0
    offset, count = min(counts.items(), key=lambda item: (-item[1], item[0]))
    fraction = count / sum(counts.values())
    return offset, max(0.0, (fraction - 1 / size) / (1 - 1 / size))


def _candidates(xs, ys, width, height):
    candidates = []
    for size in range(2, min(64, width, height) + 1):
        x, sx = _offset_score(xs, size)
        y, sy = _offset_score(ys, size)
        score = (sx * bool(xs) + sy * bool(ys)) / max(1, bool(xs) + bool(ys))
        candidates.append({"size": size, "offset": [x, y], "confidence": round(score, 4)})
    return sorted(candidates, key=lambda c: (-c["confidence"], -c["size"]))[:8]


def _sample_position(position, length, size, offset):
    cell = (position - offset) // size
    start, end = max(0, offset + cell * size), min(length, offset + (cell + 1) * size)
    return min(length - 1, max(0, (start + end - 1) // 2))


def _quantize(values, limit):
    counts = Counter(values)
    if len(counts) <= limit:
        return values
    transparent = (0, 0, 0, 0)
    has_transparent = any(c[3] == 0 for c in counts)
    if has_transparent and limit == 1:
        return [transparent] * len(values)
    opaque = [c for c in values if not has_transparent or c[3] != 0]
    if not opaque:
        return [transparent] * len(values)
    image = Image.new("RGBA", (len(opaque), 1))
    image.putdata(opaque)
    indexed = image.quantize(colors=limit - int(has_transparent), method=Image.Quantize.FASTOCTREE)
    groups = {}
    labels = list(indexed.tobytes())
    for label, color in zip(labels, opaque, strict=True):
        group = groups.setdefault(label, [0, 0, 0, 0, 0])
        for i in range(4):
            group[i] += color[i]
        group[4] += 1
    means = {k: tuple((v[i] + v[4] // 2) // v[4] for i in range(4)) for k, v in groups.items()}
    reduced = iter(means[label] for label in labels)
    return [transparent if has_transparent and c[3] == 0 else next(reduced) for c in values]


def normalize(data: bytes, width: int, height: int, colors: int, grid: int | None = None):
    """Estimate a square grid, sample to the requested size and reduce colors."""
    if type(width) is not int or type(height) is not int:
        raise ValueError("Expected integer dimensions")
    check_size(width, height)
    if type(colors) is not int or not 1 <= colors <= 256:
        raise ValueError("Colors must be between 1 and 256")
    if grid is not None and (type(grid) is not int or grid < 1):
        raise ValueError("Grid size must be a positive integer")
    _png_preflight(data)
    try:
        with Image.open(io.BytesIO(data)) as source:
            source.load()
            image = source.copy()
    except (OSError, SyntaxError) as exc:
        raise ValueError("Invalid PNG data") from exc
    sw, sh = image.size
    if grid is not None and grid > max(sw, sh):
        raise ValueError("Grid size exceeds image dimensions")
    xs, ys = _axis_edges(image)
    candidates = _candidates(xs, ys, sw, sh)
    best = candidates[0] if candidates else {"size": 1, "offset": [0, 0], "confidence": 0.0}
    # A weak period must not collapse an entire noisy sprite to one sample.
    size = grid if grid is not None else (best["size"] if best["confidence"] >= 0.75 else 1)
    offset = [_offset_score(xs, size)[0], _offset_score(ys, size)[0]] if size > 1 else [0, 0]
    warnings = []
    if grid is None and best["confidence"] < 0.75:
        warnings.append("Low grid confidence; specify a grid size manually.")
    pixels = image.load()
    values = []
    for y in range(height):
        sy = _sample_position(min(sh - 1, (2 * y + 1) * sh // (2 * height)), sh, size, offset[1])
        for x in range(width):
            sx = _sample_position(min(sw - 1, (2 * x + 1) * sw // (2 * width)), sw, size, offset[0])
            values.append(pixels[sx, sy])
    values = _quantize(values, colors)
    ids = {}
    cells = []
    for color in values:
        if color not in ids:
            ids[color] = len(ids)
        cells.append(ids[color])
    doc = {
        "format": "PASC",
        "version": "1.0",
        "name": "normalized",
        "canvas": {"width": width, "height": height},
        "palette": {str(i): "#" + bytes(c).hex().upper() for c, i in ids.items()},
        "layers": [
            {
                "name": "image",
                "visible": True,
                "encoding": "index-grid",
                "pixels": [cells[y * width : (y + 1) * width] for y in range(height)],
            }
        ],
    }
    validate_shape(doc, "PASC")
    return doc, {
        "estimated": True,
        "grid_size": size,
        "offset": offset,
        "confidence": best["confidence"] if grid is None else None,
        "candidates": candidates,
        "warnings": warnings,
        "source_size": [sw, sh],
        "target_size": [width, height],
        "colors": len(ids),
    }


def decompose(doc: dict, colors: dict):
    """Partition the rendered image into estimated background, outline and interior."""
    validate_shape(doc, "PASC")
    width, height = doc["canvas"]["width"], doc["canvas"]["height"]
    check_size(width, height, 3)
    layers = grids(doc, colors)
    image = render(width, height, layers, colors)
    values = list(struct.iter_unpack("4B", image.tobytes()))
    border = [
        values[y * width + x]
        for y in range(height)
        for x in range(width)
        if x in (0, width - 1) or y in (0, height - 1)
    ]
    background = Counter(border).most_common(1)[0][0]
    # Assign transparent pixels to the bottom layer to preserve their hidden RGB.
    palette = {}
    ids = {}
    for color in values:
        if color not in ids:
            ids[color] = len(ids)
            palette[str(ids[color])] = "#" + bytes(color).hex().upper()
    empty = (0, 0, 0, 0)
    if empty not in ids:
        ids[empty] = len(ids)
        palette[str(ids[empty])] = "#00000000"
    masks = [[[ids[empty]] * width for _ in range(height)] for _ in range(3)]
    counts = [0, 0, 0]
    for y in range(height):
        for x in range(width):
            color = values[y * width + x]
            if color == background or color[3] == 0:
                layer = 0
            elif any(
                nx < 0
                or ny < 0
                or nx >= width
                or ny >= height
                or values[ny * width + nx] == background
                or values[ny * width + nx][3] == 0
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
            ):
                layer = 1
            else:
                layer = 2
            masks[layer][y][x] = ids[color]
            counts[layer] += 1
    result = {
        "format": "PASC",
        "version": "1.0",
        "name": "decomposed",
        "canvas": {"width": width, "height": height},
        "palette": palette,
        "layers": [
            {"name": name, "visible": True, "encoding": "index-grid", "pixels": mask}
            for name, mask in zip(("background", "outline", "interior"), masks, strict=True)
        ],
    }
    validate_shape(result, "PASC")
    return result, {
        "estimated": True,
        "method": "border and four-neighbor silhouette",
        "layer_cells": dict(zip(("background", "outline", "interior"), counts, strict=True)),
        "warnings": ["Layer semantics are estimated; original layers cannot be recovered."],
    }
