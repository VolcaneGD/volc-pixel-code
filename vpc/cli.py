"""Command-line entry point for the VPC static artwork pipeline."""

import argparse
import json
import os
import platform
import sys
from importlib.metadata import version
from pathlib import Path

from PIL import Image

from . import __version__
from .analysis import analyze, difference
from .editing import edit
from .formats import decode, encode, grids, palette_file, parse_json, resolve_palette
from .pixels import import_png, png_bytes, render
from .storage import check_output, check_size, local, read_bytes, reference, save


def parser():
    cli = argparse.ArgumentParser(prog="vpc", description="VOLC Pixel Code")
    cli.add_argument("--version", action="version", version=f"vpc {__version__}")
    cli.add_argument(
        "--root", type=Path, default=Path.cwd(), help="Project root (default: current directory)"
    )
    commands = cli.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", help="Check local schemas and RGBA8 round-trip")
    doctor.add_argument("--json", action="store_true")
    studio = commands.add_parser("studio", help="Open a local PASC editor")
    studio.add_argument("source", type=Path)
    studio.add_argument("--port", type=int, default=0)
    studio.add_argument("--no-browser", action="store_true")
    studio.set_defaults(json=False)
    for name, help_text in (
        ("normalize", "Estimate a pixel grid and reduce PNG colors"),
        ("decompose", "Estimate background, outline and interior layers"),
        ("animate", "Export a VPC animation manifest"),
        ("tile", "Repeat a PASC tile and inspect seams"),
    ):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("source", type=Path)
        sub.add_argument("-o", "--output", type=Path, required=True)
        sub.add_argument("--force", action="store_true")
        sub.add_argument("--json", action="store_true")
        if name == "normalize":
            sub.add_argument(
                "--size", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"), required=True
            )
            sub.add_argument("--colors", type=int, required=True)
            sub.add_argument("--grid", type=int, help="Manual source cell size in pixels")
        elif name == "animate":
            sub.add_argument(
                "--format", choices=("sheet", "sequence", "gif", "apng"), required=True
            )
        elif name == "tile":
            sub.add_argument("--repeat", type=int, default=3)
    for command in (
        "validate",
        "import",
        "render",
        "preview",
        "palette",
        "draw",
        "edit",
        "diff",
        "analyze",
    ):
        sub = commands.add_parser(command)
        if command == "palette":
            sub.add_argument("action", choices=["embed", "extract", "link"])
        sub.add_argument("source", type=Path)
        sub.add_argument("--json", action="store_true")
        if command in ("draw", "edit"):
            sub.add_argument("operation", type=Path, help="JSON drawing or edit operation")
        if command == "diff":
            sub.add_argument("other", type=Path, help="Second PASC document")
        if command not in ("validate", "analyze"):
            sub.add_argument(
                "-o", "--output", type=Path, required=command not in ("render", "diff")
            )
            sub.add_argument("--force", action="store_true")
        if command == "palette":
            sub.add_argument("external", nargs="?", type=Path)
            sub.add_argument("--pin", action="store_true", help="Pin linked PASP to its SHA-256")
        if command in ("preview", "render"):
            variants = sub.add_mutually_exclusive_group()
            variants.add_argument("--palette", type=Path)
            if command == "render":
                variants.add_argument("--palettes", type=Path)
                sub.add_argument("--out-dir", type=Path)
            else:
                sub.add_argument("--scale", type=int, default=8)
    return cli


def palette_document(args, doc, colors, output):
    if args.action != "link" and (args.external or args.pin):
        raise ValueError("Only link accepts an external file or --pin")
    if args.action == "extract":
        return {"format": "PASP", "version": "1.0", "colors": colors}
    result = doc.copy()
    for key in ("palette", "palette_ref", "palette_sha256", "palette_override"):
        result.pop(key, None)
    if args.action == "embed":
        result["palette"] = colors
    else:
        if not args.external:
            raise ValueError("link requires a PASP file")
        path = local(args.root, args.external)
        if path == output:
            raise ValueError("Cannot overwrite the linked palette")
        replacement, digest = palette_file(path)
        grids(doc, replacement)
        result["palette_ref"] = Path(os.path.relpath(path, output.parent)).as_posix()
        if args.pin:
            result["palette_sha256"] = digest
    return result


def draw(doc, colors, scale=1):
    width, height = doc["canvas"]["width"], doc["canvas"]["height"]
    check_size(width * scale, height * scale)
    image = render(width, height, grids(doc, colors), colors)
    if scale != 1:
        image = image.resize((width * scale, height * scale), Image.Resampling.NEAREST)
    return png_bytes(image)


def batch(args, doc, protected):
    if args.output or not args.out_dir:
        raise ValueError("--palettes requires --out-dir and excludes -o")
    directory = local(args.root, args.palettes)
    destination = local(args.root, args.out_dir)
    if not directory.is_dir() or (destination.exists() and not destination.is_dir()):
        raise ValueError("Expected palette and output directories")
    plan = {}
    for path in sorted(directory.glob("*.pasp")):
        output = local(args.root, destination / (path.stem + ".png"))
        if output in plan or output.parent != destination or output in protected:
            raise ValueError(f"OUTPUT_EXISTS: output collision: {output}")
        check_output(output, args.force)
        colors, _ = palette_file(local(args.root, path))
        grids(doc, colors)
        plan[output] = colors
    if not plan:
        raise ValueError("No .pasp files found")
    completed = []
    try:
        for output, colors in plan.items():
            save(output, draw(doc, colors), args.force)
            completed.append(str(output))
    except OSError as exc:
        remaining = [str(path) for path in list(plan)[len(completed) :]]
        raise OSError(f"{exc}. Completed: {completed}. Pending: {remaining}") from exc
    return {"outputs": completed}


def load_artwork(root, source, protected):
    doc = decode(read_bytes(source), "PASC")
    if "palette_ref" in doc:
        protected.add(reference(root, source.parent, doc["palette_ref"]))
    colors = resolve_palette(doc, root, source)
    grids(doc, colors)
    return doc, colors


def artwork_image(doc, colors):
    return render(**doc["canvas"], layers=grids(doc, colors), palette=colors)


def diagnose():
    sample = Image.new("RGBA", (2, 1))
    sample.putdata([(10, 20, 30, 0), (40, 50, 60, 127)])
    doc = decode(encode(import_png(png_bytes(sample))), "PASC")
    palette = {"format": "PASP", "version": "1.0", "colors": doc["palette"]}
    colors = decode(encode(palette), "PASP")["colors"]
    restored = artwork_image(doc, colors)
    if restored.size != sample.size or restored.tobytes() != sample.tobytes():
        raise ValueError("RGBA8 self-check failed")
    return {
        "version": __version__,
        "python": platform.python_version(),
        "platform": platform.system(),
        "architecture": platform.machine(),
        "pillow": version("Pillow"),
        "jsonschema": version("jsonschema"),
        "schemas": ["PASC 1.0", "PASP 1.0"],
        "rgba8_roundtrip": True,
    }


def run(args):
    if args.command == "doctor":
        return diagnose()
    if str(args.root).startswith(("\\\\", "//")):
        raise ValueError("PATH_OUTSIDE_PROJECT: network roots are unsupported")
    args.root = args.root.resolve(strict=True)
    source = local(args.root, args.source)
    protected = {source}
    report = {}
    if args.command == "studio":
        from .studio import serve

        if not 0 <= args.port <= 65535:
            raise ValueError("Port must be 0–65535")
        serve(args.root, source, args.port, not args.no_browser)
        return {}
    if args.command in ("normalize", "decompose", "animate", "tile"):
        output = local(args.root, args.output)
        if output == source:
            raise ValueError("Choose an output distinct from the input files")
        if args.command in ("animate", "tile"):
            from .animation import export_animation, export_tile

            if args.command == "tile":
                return export_tile(args.root, source, output, args.repeat, args.force)
            return export_animation(args.root, source, output, args.format, args.force)
        from .normalize import decompose, normalize

        check_output(output, args.force)
        if args.command == "normalize":
            result, report = normalize(read_bytes(source), *args.size, args.colors, args.grid)
        else:
            doc, colors = load_artwork(args.root, source, protected)
            if output in protected:
                raise ValueError("Cannot overwrite the source palette")
            result, report = decompose(doc, colors)
        save(output, encode(result), args.force)
        return {"output": str(output), **report}
    if args.command == "validate" and source.suffix.lower() == ".pasp":
        return {"format": "PASP", "colors": len(decode(read_bytes(source), "PASP")["colors"])}
    if args.command == "import":
        doc = import_png(read_bytes(source))
    else:
        doc, colors = load_artwork(args.root, source, protected)
    if args.command == "analyze":
        return analyze(artwork_image(doc, colors))
    if args.command == "diff":
        other = local(args.root, args.other)
        protected.add(other)
        second = load_artwork(args.root, other, protected)
        report, mask = difference(artwork_image(doc, colors), artwork_image(*second))
        if not args.output:
            return report
    if args.command in ("draw", "edit"):
        operation = local(args.root, args.operation)
        protected.add(operation)
    if args.command == "validate":
        return {"format": "PASC", **doc["canvas"], "layers": len(doc["layers"])}
    if args.command == "render" and args.palettes:
        return batch(args, doc, protected)
    if not args.output or getattr(args, "out_dir", None):
        raise ValueError("Use -o FILE for a single output")
    output = local(args.root, args.output)
    if getattr(args, "palette", None):
        protected.add(local(args.root, args.palette))
    if output in protected:
        raise ValueError("Choose an output distinct from the input files")
    if args.command == "diff":
        payload = png_bytes(mask)
    elif args.command in ("draw", "edit"):
        updated, count = edit(doc, colors, parse_json(read_bytes(operation)))
        if "palette_ref" in updated:
            palette = reference(args.root, source.parent, doc["palette_ref"])
            updated["palette_ref"] = Path(os.path.relpath(palette, output.parent)).as_posix()
        report, _ = difference(artwork_image(doc, colors), artwork_image(updated, colors))
        report["edited_cells"] = count
        payload = encode(updated)
    elif args.command == "import":
        payload = encode(doc)
    elif args.command == "palette":
        payload = encode(palette_document(args, doc, colors, output))
    else:
        if args.palette:
            colors, _ = palette_file(local(args.root, args.palette))
        payload = draw(doc, colors, getattr(args, "scale", 1))
    save(output, payload, args.force)
    return {"output": str(output), **report}


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = run(args)
    except (OSError, ValueError, RecursionError) as exc:
        if args.json:
            print(json.dumps({"status": "error", "errors": [str(exc)]}))
        else:
            print(f"vpc: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"status": "ok", **result}))
    elif args.command in (
        "analyze",
        "diff",
        "draw",
        "edit",
        "doctor",
        "normalize",
        "decompose",
        "animate",
        "tile",
    ):
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print("OK", *result.values())
    return 0
