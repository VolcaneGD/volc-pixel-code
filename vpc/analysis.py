"""Deterministic analysis of RGBA images. Coordinates use (x, y) order."""

from collections import Counter

from PIL import Image

REPORT_LIMIT = 1000


def _require_rgba(image: Image.Image) -> None:
    if image.mode != "RGBA":
        raise ValueError("Expected an RGBA image")


def _hex(pixel: tuple[int, int, int, int]) -> str:
    return "#" + "".join(f"{channel:02X}" for channel in pixel)


def _pixels(image: Image.Image):
    if hasattr(image, "get_flattened_data"):
        return image.get_flattened_data()
    return image.getdata()


def analyze(image: Image.Image) -> dict:
    """Analyze exact RGBA values. X symmetry mirrors left/right, Y top/bottom.

    An isolated visible pixel has no matching RGBA neighbor in its eight neighbors.
    The content box is half-open and includes only pixels with nonzero alpha.
    """
    _require_rgba(image)
    width, height = image.size
    pixels = list(_pixels(image))
    colors = Counter(pixels)
    alpha = Counter(pixel[3] for pixel in pixels)
    isolated = []
    isolated_count = 0
    x_symmetric = True
    y_symmetric = True
    for y in range(height):
        for x in range(width):
            pixel = pixels[y * width + x]
            x_symmetric &= pixel == pixels[y * width + width - 1 - x]
            y_symmetric &= pixel == pixels[(height - 1 - y) * width + x]
            if pixel[3] and not any(
                pixels[ny * width + nx] == pixel
                for ny in range(max(0, y - 1), min(height, y + 2))
                for nx in range(max(0, x - 1), min(width, x + 2))
                if (nx, ny) != (x, y)
            ):
                isolated_count += 1
                if len(isolated) < REPORT_LIMIT:
                    isolated.append([x, y])
    bbox = image.getchannel("A").getbbox()
    return {
        "size": [width, height],
        "color_count": len(colors),
        "colors": [
            {"rgba": _hex(pixel), "count": count}
            for pixel, count in sorted(colors.items())[:REPORT_LIMIT]
        ],
        "colors_truncated": len(colors) > REPORT_LIMIT,
        "alpha": {
            "transparent": alpha[0],
            "opaque": alpha[255],
            "partial": sum(n for a, n in alpha.items() if 0 < a < 255),
        },
        "content_bbox": list(bbox) if bbox else None,
        "isolated_count": isolated_count,
        "isolated_pixels": isolated,
        "isolated_truncated": isolated_count > len(isolated),
        "x_symmetric": x_symmetric,
        "y_symmetric": y_symmetric,
    }


def difference(before: Image.Image, after: Image.Image) -> tuple[dict, Image.Image]:
    """Compare all RGBA channels and mark changed pixels red on a clear mask."""
    _require_rgba(before)
    _require_rgba(after)
    if before.size != after.size:
        raise ValueError("Image dimensions must match")
    width, _ = before.size
    coordinates = []
    changed_count = 0
    mask = Image.new("RGBA", before.size)
    mask_pixels = mask.load()
    for index, (old, new) in enumerate(zip(_pixels(before), _pixels(after), strict=True)):
        if old != new:
            x, y = index % width, index // width
            changed_count += 1
            if len(coordinates) < REPORT_LIMIT:
                coordinates.append([x, y])
            mask_pixels[x, y] = (255, 0, 0, 255)
    return {
        "changed_count": changed_count,
        "coordinates": coordinates,
        "truncated": changed_count > len(coordinates),
    }, mask
