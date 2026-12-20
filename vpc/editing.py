"""Integer-grid editing. Work only on a copy of the selected layer region."""

from PIL import Image, ImageDraw, ImageOps

from .formats import grids

FIELDS = {
    "point": {"at", "fill"},
    "line": {"points", "fill"},
    "rectangle": {"box", "fill", "outline"},
    "ellipse": {"box", "fill", "outline"},
    "circle": {"center", "radius", "fill", "outline"},
    "polygon": {"points", "fill", "outline"},
    "flood": {"at", "fill"},
    "replace": {"from", "fill"},
    "flip": {"axis"},
    "rotate": {"degrees"},
    "move": {"offset", "fill"},
}


def integers(value, count, field):
    if not isinstance(value, list) or len(value) != count or any(type(v) is not int for v in value):
        raise ValueError(f"{field}: expected {count} integers")
    return value


def edit(doc, colors, operation):
    if not isinstance(operation, dict):
        raise ValueError("Expected one operation object")
    kind = operation.get("operation")
    if not isinstance(kind, str) or kind not in FIELDS:
        raise ValueError("Unknown operation")
    extras = operation.keys() - FIELDS[kind] - {"layer", "operation", "region", "mirror"}
    if extras:
        raise ValueError(f"Unexpected fields: {sorted(extras)}")
    layers = [layer for layer in doc["layers"] if layer["name"] == operation.get("layer")]
    if len(layers) != 1:
        raise ValueError("Specify a unique layer name")
    layer = layers[0]
    width, height = doc["canvas"]["width"], doc["canvas"]["height"]
    x, y, w, h = integers(operation.get("region", [0, 0, width, height]), 4, "region")
    if min(x, y) < 0 or min(w, h) < 1 or x + w > width or y + h > height:
        raise ValueError("Invalid region: expected x,y,width,height inside canvas")

    def point(value):
        px, py = integers(value, 2, "point")
        if not (x <= px < x + w and y <= py < y + h):
            raise ValueError(f"Outside region: ({px},{py})")
        return px - x, py - y

    # Compact local indices keep arbitrary PASC IDs out of Pillow's signed 32-bit channel.
    symbols = layer.get("symbols")
    cells = list(symbols) if symbols is not None else [int(key) for key in colors]
    indices = {cell: i for i, cell in enumerate(cells)}

    def ink(field):
        value = operation.get(field)
        if symbols is not None and type(value) is int:
            value = next((s for s, number in symbols.items() if number == value), None)
        if type(value) not in (str, int) or value not in indices:
            raise ValueError(f"Unknown {field} color: {value!r}")
        return indices[value]

    rows = layer["pixels"]
    tile = Image.new("I", (w, h))
    tile.putdata([indices[c] for row in rows[y : y + h] for c in row[x : x + w]])
    mirror = operation.get("mirror")
    if mirror is not None and (
        mirror not in ("x", "y", "both")
        or kind not in ("point", "line", "rectangle", "ellipse", "circle", "polygon")
    ):
        raise ValueError("mirror requires a drawing primitive and x, y or both")
    if kind == "flip":
        axis = operation.get("axis")
        if axis not in ("x", "y"):
            raise ValueError("axis must be x or y")
        tile = ImageOps.mirror(tile) if axis == "x" else ImageOps.flip(tile)
    elif kind == "rotate":
        degrees = operation.get("degrees")
        if type(degrees) is not int or degrees not in (90, 180, 270) or (degrees != 180 and w != h):
            raise ValueError("Use 180 degrees, or 90/270 for a square region")
        tile = tile.rotate(-degrees)
    elif kind == "move":
        dx, dy = integers(operation.get("offset"), 2, "offset")
        if abs(dx) >= w or abs(dy) >= h:
            raise ValueError("Move would discard the entire region")
        shifted = Image.new("I", tile.size, ink("fill"))
        shifted.paste(tile, (dx, dy))
        tile = shifted
    elif kind == "replace":
        old, new = ink("from"), ink("fill")
        pixels = tile.load()
        for j in range(h):
            for i in range(w):
                if pixels[i, j] == old:
                    pixels[i, j] = new
    elif kind == "flood":
        ImageDraw.floodfill(tile, point(operation.get("at")), ink("fill"))
    else:
        marks = Image.new("I", tile.size, -1)
        pen = ImageDraw.Draw(marks)
        fill = ink("fill") if "fill" in operation else None
        outline = ink("outline") if "outline" in operation else None
        if fill is None and outline is None:
            raise ValueError("A fill or outline is required")
        if kind == "point":
            pen.point(point(operation.get("at")), fill)
        elif kind in ("line", "polygon"):
            points = operation.get("points")
            if not isinstance(points, list) or len(points) < (2 if kind == "line" else 3):
                raise ValueError("Insufficient points")
            coords = [point(p) for p in points]
            if kind == "line":
                pen.line(coords, fill)
            else:
                pen.polygon(coords, fill, outline)
        else:
            if kind == "circle":
                cx, cy = integers(operation.get("center"), 2, "center")
                radius = operation.get("radius")
                if type(radius) is not int or radius < 0:
                    raise ValueError("Expected nonnegative integer radius")
                bounds = [cx - radius, cy - radius, cx + radius, cy + radius]
            else:
                bounds = integers(operation.get("box"), 4, "box")
            lo, hi = point(bounds[:2]), point(bounds[2:])
            if lo[0] > hi[0] or lo[1] > hi[1]:
                raise ValueError("Reversed box")
            if lo == hi:
                pen.point(lo, outline if outline is not None else fill)
            elif kind == "rectangle":
                pen.rectangle((lo, hi), fill, outline)
            else:
                pen.ellipse((lo, hi), fill, outline)
        pixels = tile.load()
        strokes = marks.load()
        for j in range(h):
            for i in range(w):
                color = strokes[i, j]
                if color < 0:
                    continue
                pixels[i, j] = color
                if mirror in ("x", "both"):
                    pixels[w - 1 - i, j] = color
                if mirror in ("y", "both"):
                    pixels[i, h - 1 - j] = color
                if mirror == "both":
                    pixels[w - 1 - i, h - 1 - j] = color

    result_rows = rows.copy()
    changed = 0
    for j in range(h):
        row = list(rows[y + j])
        for i in range(w):
            new_cell = cells[tile.getpixel((i, j))]
            changed += row[x + i] != new_cell
            row[x + i] = new_cell
        result_rows[y + j] = "".join(row) if symbols is not None else row
    updated = dict(layer, pixels=result_rows)
    result = dict(doc, layers=[updated if item is layer else item for item in doc["layers"]])
    grids(result, colors)
    return result, changed
