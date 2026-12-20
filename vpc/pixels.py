"""Lossless RGBA8 PNG conversion and deterministic PASC layer rendering."""

import io
import re
import struct

from PIL import Image

from .storage import MAX_BYTES, check_size

_HEX = re.compile(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?\Z")
_ID = re.compile(r"(?:0|[1-9][0-9]*)\Z")


def _png_preflight(data):
    if not isinstance(data, bytes) or len(data) > MAX_BYTES:
        raise ValueError("Invalid PNG input or byte limit exceeded")
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[8:16] != b"\x00\x00\x00\x0dIHDR":
        raise ValueError("Expected a PNG with an IHDR")
    width, height, depth, color, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", data[16:29]
    )
    check_size(width, height)
    if depth != 8 or color != 6 or compression or filtering or interlace not in (0, 1):
        raise ValueError("Expected RGBA8 PNG")
    offset = 8
    while offset + 12 <= len(data):
        size = int.from_bytes(data[offset : offset + 4], "big")
        kind = data[offset + 4 : offset + 8]
        end = offset + size + 12
        if end > len(data):
            raise ValueError("Truncated PNG chunk")
        if kind == b"acTL":
            raise ValueError("Animated PNG is unsupported")
        if kind == b"IEND":
            if size != 0:
                raise ValueError("Invalid PNG end")
            return
        offset = end
    raise ValueError("Missing PNG end")


def import_png(data: bytes) -> dict:
    """Import exact stored RGBA values, assigning IDs in first-seen order."""
    _png_preflight(data)
    try:
        with Image.open(io.BytesIO(data)) as image:
            if (
                image.format != "PNG"
                or image.mode != "RGBA"
                or getattr(image, "is_animated", False)
            ):
                raise ValueError("Expected a static RGBA8 PNG")
            image.load()
            width, height = image.size
            pixels = image.load()
            ids = {}
            palette = {}
            rows = []
            for y in range(height):
                row = []
                for x in range(width):
                    rgba = pixels[x, y]
                    if rgba not in ids:
                        index = len(ids)
                        ids[rgba] = index
                        palette[str(index)] = "#" + bytes(rgba).hex().upper()
                    row.append(ids[rgba])
                rows.append(row)
    except (OSError, SyntaxError, struct.error) as exc:
        raise ValueError("Invalid PNG data") from exc
    return {
        "format": "PASC",
        "version": "1.0",
        "name": "imported",
        "canvas": {"width": width, "height": height},
        "palette": palette,
        "layers": [{"name": "image", "visible": True, "encoding": "index-grid", "pixels": rows}],
    }


def _over(dst, src):
    sa, da = src[3], dst[3]
    if sa == 0:
        return dst
    if sa == 255:
        return src
    # Keep the unrounded alpha numerator for the color calculation.
    a = sa * 255 + da * (255 - sa)
    rgb = tuple((src[i] * sa * 255 + dst[i] * da * (255 - sa) + a // 2) // a for i in range(3))
    return bytes((*rgb, (a + 127) // 255))


def render(width: int, height: int, layers: list, palette: dict) -> Image.Image:
    """Render visible numeric grids in bottom-to-top order."""
    if not isinstance(layers, list) or not isinstance(palette, dict):
        raise ValueError("Expected layers and a palette")
    check_size(width, height, max(1, len(layers)))
    if not layers:
        return Image.new("RGBA", (width, height))
    colors = {}
    for key, value in palette.items():
        if (
            not isinstance(key, str)
            or not _ID.fullmatch(key)
            or not isinstance(value, str)
            or not _HEX.fullmatch(value)
        ):
            raise ValueError("Invalid palette entry")
        color = bytes.fromhex(value[1:])
        colors[int(key)] = color if len(color) == 4 else color + b"\xff"
    result = None
    for layer in layers:
        if not isinstance(layer, (list, tuple)) or len(layer) != height:
            raise ValueError("Invalid layer height")
        current = bytearray()
        for row in layer:
            if not isinstance(row, (list, tuple)) or len(row) != width:
                raise ValueError("Invalid layer width")
            for index in row:
                if type(index) is not int or index not in colors:
                    raise ValueError("Undefined or invalid pixel ID")
                current.extend(colors[index])
        if result is None:
            result = current
        else:
            for i in range(0, len(current), 4):
                if current[i + 3]:
                    result[i : i + 4] = _over(result[i : i + 4], current[i : i + 4])
    return Image.frombytes("RGBA", (width, height), bytes(result))


def png_bytes(image: Image.Image) -> bytes:
    """Encode an RGBA image as PNG."""
    if not isinstance(image, Image.Image) or image.mode != "RGBA":
        raise ValueError("Expected an RGBA image")
    check_size(*image.size)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
