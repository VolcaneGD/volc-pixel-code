"""Local animation exports and repeated-tile diagnostics."""

import io
import struct

from PIL import Image

from .formats import parse_json
from .pixels import png_bytes
from .storage import check_output, check_size, local, read_bytes, reference, save


def _integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"INVALID_FORMAT: {label} must be an integer in {low}..{high}")
    return value


def _artwork(root, source, protected):
    from .cli import artwork_image, load_artwork

    protected.add(source)
    doc, colors = load_artwork(root, source, protected)
    return artwork_image(doc, colors)


def _plan(root, paths, protected, force):
    resolved = []
    for path in paths:
        path = local(root, path)
        if path in protected or path in resolved:
            raise ValueError(f"OUTPUT_EXISTS: output collision: {path}")
        check_output(path, force)
        resolved.append(path)
    return resolved


def _gif_frame(image):
    # Reserve index 255 for transparent pixels. GIF has binary alpha.
    rgb = image.convert("RGB").quantize(colors=255)
    alpha = image.getchannel("A")
    rgb.paste(255, mask=alpha.point(lambda a: 255 if a < 128 else 0))
    rgb.info["transparency"] = 255
    return rgb


def export_animation(root, source, output, kind, force=False):
    """Export sheet, sequence, gif or apng; return frame placement and timing."""
    root = root.resolve(strict=True)
    source = local(root, source)
    output = local(root, output)
    if kind not in ("sheet", "sequence", "gif", "apng"):
        raise ValueError("INVALID_FORMAT: unknown animation output kind")
    doc = parse_json(read_bytes(source))
    if not isinstance(doc, dict) or doc.get("format") != "VPC-Animation":
        raise ValueError("INVALID_FORMAT: expected VPC-Animation")
    if doc.get("version") != "1.0":
        raise ValueError("UNSUPPORTED_VERSION: expected 1.0")
    if set(doc) != {"format", "version", "loop", "columns", "frames"}:
        raise ValueError("INVALID_FORMAT: unexpected or missing animation fields")
    if type(doc["loop"]) is not bool:
        raise ValueError("INVALID_FORMAT: loop must be boolean")
    frames = doc["frames"]
    if not isinstance(frames, list) or not 1 <= len(frames) <= 256:
        raise ValueError("INVALID_FORMAT: expected 1..256 frames")
    columns = _integer(doc["columns"], 1, len(frames), "columns")
    protected = {source}
    images, metadata = [], []
    size = None
    for index, frame in enumerate(frames):
        if not isinstance(frame, dict) or set(frame) != {"source", "duration_ms", "anchor"}:
            raise ValueError("INVALID_FORMAT: invalid frame fields")
        if not isinstance(frame["source"], str) or not frame["source"]:
            raise ValueError("INVALID_FORMAT: invalid frame source")
        duration = _integer(frame["duration_ms"], 1, 65535, "duration_ms")
        path = reference(root, source.parent, frame["source"])
        image = _artwork(root, path, protected)
        if size is None:
            size = image.size
            check_size(*size, len(frames))
        elif image.size != size:
            raise ValueError("DIMENSION_MISMATCH: frames must have identical dimensions")
        anchor = frame["anchor"]
        if not isinstance(anchor, list) or len(anchor) != 2:
            raise ValueError("INVALID_FORMAT: anchor must contain two integers")
        for coordinate, side in zip(anchor, size, strict=True):
            _integer(coordinate, 0, side - 1, "anchor")
        images.append(image)
        metadata.append(
            {
                "index": index,
                "source": frame["source"],
                "duration_ms": duration,
                "anchor": anchor,
                "cell": [index % columns, index // columns],
                "position": [(index % columns) * size[0], (index // columns) * size[1]],
            }
        )
    report = {"kind": kind, "frame_size": list(size), "loop": doc["loop"], "frames": metadata}
    warnings = []
    if kind == "sequence":
        if output.exists() and not output.is_dir():
            raise ValueError("OUTPUT_EXISTS: expected output directory")
        paths = _plan(
            root, [output / f"frame_{i:03d}.png" for i in range(len(images))], protected, force
        )
        payloads = [png_bytes(image) for image in images]
    else:
        paths = _plan(root, [output], protected, force)
        if kind == "sheet":
            rows = (len(images) + columns - 1) // columns
            sheet_size = (size[0] * columns, size[1] * rows)
            check_size(*sheet_size)
            sheet = Image.new("RGBA", sheet_size)
            for image, frame in zip(images, metadata, strict=True):
                sheet.paste(image, tuple(frame["position"]))
            report["sheet_size"] = list(sheet_size)
            payloads = [png_bytes(sheet)]
        else:
            stream = io.BytesIO()
            durations = [f["duration_ms"] for f in metadata]
            options = {"save_all": True, "loop": 0 if doc["loop"] else 1}
            if kind == "gif":
                encoded = [_gif_frame(image) for image in images]
                durations = [max(10, ((d + 5) // 10) * 10) for d in durations]
                options.update(disposal=2, transparency=255, optimize=False)
                warnings.append(
                    "GIF supports 256 colors and binary transparency; alpha below 128 is transparent."
                )
                if not doc["loop"]:
                    options.pop("loop")  # No loop extension means play once.
            else:
                encoded = images
                options.update(disposal=0, blend=0)
            try:
                encoded[0].save(
                    stream,
                    format="GIF" if kind == "gif" else "PNG",
                    append_images=encoded[1:],
                    duration=durations,
                    **options,
                )
            except (OverflowError, ValueError, TypeError, struct.error) as exc:
                raise ValueError("Cannot encode frame durations; split long holds") from exc
            payloads = [stream.getvalue()]
            with Image.open(io.BytesIO(payloads[0])) as result:
                actual = []
                for i in range(getattr(result, "n_frames", 1)):
                    result.seek(i)
                    actual.append(result.info.get("duration", 0))
            report["encoded_duration_ms"] = actual
            if len(actual) != len(images):
                warnings.append("The encoder combined identical consecutive frames.")
    completed = []
    try:
        for path, payload in zip(paths, payloads, strict=True):
            save(path, payload, force)
            completed.append(str(path))
    except OSError as exc:
        raise OSError(
            f"{exc}. Completed: {completed}. Pending: {list(map(str, paths[len(completed) :]))}"
        ) from exc
    report.update(outputs=completed, warnings=warnings)
    return report


def export_tile(root, source, output, repeat, force=False):
    """Repeat a PASC in a square grid and report unequal opposing edge pixels."""
    root = root.resolve(strict=True)
    source, output = local(root, source), local(root, output)
    _integer(repeat, 1, 256, "repeat")
    protected = set()
    image = _artwork(root, source, protected)
    _plan(root, [output], protected, force)
    width, height = image.size
    check_size(width * repeat, height * repeat)
    pixels = image.load()
    horizontal = sum(pixels[0, y] != pixels[width - 1, y] for y in range(height))
    vertical = sum(pixels[x, 0] != pixels[x, height - 1] for x in range(width))
    tiled = Image.new("RGBA", (width * repeat, height * repeat))
    for y in range(repeat):
        for x in range(repeat):
            tiled.paste(image, (x * width, y * height))
    save(output, png_bytes(tiled), force)
    return {
        "outputs": [str(output)],
        "size": list(tiled.size),
        "repeat": repeat,
        "boundary": {
            "left_right_mismatches": horizontal,
            "top_bottom_mismatches": vertical,
            "matching_edges": horizontal == vertical == 0,
        },
    }
