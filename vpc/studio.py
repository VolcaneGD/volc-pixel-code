"""Loopback-only Pixel Code Studio and its in-memory editing session."""

import base64
import hashlib
import json
import mimetypes
import re
import secrets
import threading
import webbrowser
from contextlib import suppress
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path, PureWindowsPath

from .formats import decode, encode, grids, palette_file, resolve_palette
from .pixels import render
from .storage import local, read_bytes, reference, save

WEB = Path(__file__).parent / "web"
MAX_REQUEST = 8 * 1024 * 1024


class Conflict(ValueError):
    """The session or its source changed since the caller loaded it."""


class Session:
    def __init__(self, root, source):
        self.root = root.resolve()
        self.source = local(self.root, source)
        self.load()

    def fingerprint(self):
        return self.fingerprint_for(self.doc)

    def fingerprint_for(self, doc):
        paths = {self.source}
        for path in self.source.parent.iterdir():
            if path.suffix.lower() == ".pasp":
                paths.add(path)
        if "palette_ref" in doc:
            paths.add(reference(self.root, self.source.parent, doc["palette_ref"]))
        result = []
        for path in sorted(paths):
            try:
                safe = local(self.root, path)
                digest = hashlib.sha256(read_bytes(safe)).hexdigest()
            except (OSError, ValueError):
                digest = None
            result.append((str(path), digest))
        return result

    def load(self):
        if local(self.root, self.source) != self.source:
            raise Conflict("The source path changed.")
        raw = read_bytes(self.source)
        doc = decode(raw, "PASC")
        stamp = self.fingerprint_for(doc)
        original = resolve_palette(doc, self.root, self.source)
        grids(doc, original)
        variants = {}
        for path in sorted(self.source.parent.iterdir()):
            if path.suffix.lower() != ".pasp" or not path.is_file():
                continue
            try:
                colors, _ = palette_file(local(self.root, path))
                grids(doc, colors)
            except (OSError, ValueError):
                continue
            variants[path.name] = colors
        if (
            dict(stamp).get(str(self.source)) != hashlib.sha256(raw).hexdigest()
            or self.fingerprint_for(doc) != stamp
        ):
            raise Conflict("File changed during load. Please reload.")
        if stamp != getattr(self, "stamp", None):
            self.revision = secrets.token_urlsafe(18)
        self.stamp = stamp
        self.variants = variants
        self.doc = doc
        self.colors = original

    def prepare(self, points, palette):
        if not isinstance(palette, str) or (palette and palette not in self.variants):
            raise ValueError("Unknown or incompatible palette")
        colors = self.variants[palette] if palette else self.colors
        if not isinstance(points, list) or len(points) > 1_000_000:
            raise ValueError("Invalid points")
        doc = deepcopy(self.doc)
        width, height = doc["canvas"]["width"], doc["canvas"]["height"]
        for point in points:
            if not isinstance(point, list) or len(point) != 4:
                raise ValueError("Expected [layer,x,y,colorId]")
            index, x, y, color = point
            if (
                any(type(v) is not int for v in (index, x, y))
                or not 0 <= index < len(doc["layers"])
                or not 0 <= x < width
                or not 0 <= y < height
                or not isinstance(color, str)
                or color not in colors
            ):
                raise ValueError("Invalid pixel coordinate or color")
            layer = doc["layers"][index]
            if "symbols" in layer:
                symbol = next((s for s, n in layer["symbols"].items() if str(n) == color), None)
                if symbol is not None:
                    row = layer["pixels"][y]
                    layer["pixels"][y] = row[:x] + symbol + row[x + 1 :]
                    continue
                symbols = layer.pop("symbols")
                layer["pixels"] = [[symbols[c] for c in row] for row in layer["pixels"]]
                layer["encoding"] = "index-grid"
            layer["pixels"][y][x] = int(color)
        if palette:
            for key in ("palette_ref", "palette_sha256", "palette_override"):
                doc.pop(key, None)
            doc["palette"] = colors
        grids(doc, colors)
        return doc, colors

    def response(self, doc, colors, palette):
        width, height = doc["canvas"]["width"], doc["canvas"]["height"]
        rgba = render(width, height, grids(doc, colors), colors).tobytes()
        return {
            "name": self.source.name,
            "width": width,
            "height": height,
            "colors": colors,
            "layers": [
                {"name": layer["name"], "visible": layer["visible"]} for layer in doc["layers"]
            ],
            "palettes": list(self.variants),
            "palette": palette,
            "rgba": base64.b64encode(rgba).decode("ascii"),
            "revision": self.revision,
        }

    def request(self, data):
        if not isinstance(data, dict):
            raise ValueError("Expected an object")
        action = data.get("action")
        if action == "load":
            self.load()
            return self.response(self.doc, self.colors, "")
        stale = data.get("revision") != self.revision
        if action == "poll":
            return {"changed": stale or self.fingerprint() != self.stamp}
        if stale:
            raise Conflict("Session changed. Reload or save a copy.")
        if action not in ("preview", "save", "saveAs"):
            raise ValueError("Unknown action")
        palette = data.get("palette", "")
        doc, colors = self.prepare(data.get("points", []), palette)
        if action != "preview":
            if action == "save":
                if local(self.root, self.source) != self.source or self.fingerprint() != self.stamp:
                    raise Conflict("Source or palette changed. Reload or save a copy.")
                target = self.source
            else:
                name = data.get("name")
                if (
                    not isinstance(name, str)
                    or not name
                    or PureWindowsPath(name).name != name
                    or "/" in name
                    or ":" in name
                    or name.endswith((" ", "."))
                    or PureWindowsPath(name).is_reserved()
                    or Path(name).suffix.lower() != ".pasc"
                ):
                    raise ValueError("Expected a new sibling .pasc filename")
                target = local(self.root, self.source.parent / name)
                if target.parent != self.source.parent or target.exists():
                    raise Conflict("Destination already exists or is outside the folder")
                if self.fingerprint() != self.stamp and "palette_ref" in doc:
                    for key in ("palette_ref", "palette_sha256", "palette_override"):
                        doc.pop(key, None)
                    doc["palette"] = colors
            save(target, encode(doc), force=action == "save")
            self.source = target
            # Keep the saved snapshot even if an external change races with the write.
            self.doc, self.colors = doc, colors
            self.revision = secrets.token_urlsafe(18)
            self.load()
            return self.response(self.doc, self.colors, "")
        return self.response(doc, colors, palette)


def create_server(root: Path, source: Path, port=0):
    session = Session(root, source)
    token = secrets.token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def send_body(self, status, content_type, body):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data: blob:; "
                "object-src 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def json_body(self, status, obj):
            self.send_body(
                status,
                "application/json; charset=utf-8",
                json.dumps(obj, ensure_ascii=False).encode("utf-8"),
            )

        def trusted(self):
            host = f"127.0.0.1:{self.server.server_port}"
            origin = self.headers.get("Origin")
            return self.headers.get_all("Host") == [host] and (
                origin is None or origin == f"http://{host}"
            )

        def do_GET(self):
            prefix = f"/{token}/"
            files = {
                "": "index.html",
                "index.html": "index.html",
                "app.js": "app.js",
                "style.css": "style.css",
                "flame.png": "flame.png",
            }
            name = self.path.removeprefix(prefix)
            if not self.trusted() or not self.path.startswith(prefix) or name not in files:
                self.json_body(404, {"error": "Not found"})
                return
            try:
                path = WEB / files[name]
                self.send_body(
                    200,
                    mimetypes.guess_type(path)[0] or "application/octet-stream",
                    path.read_bytes(),
                )
            except OSError:
                self.json_body(404, {"error": "Asset not found"})

        def do_POST(self):
            if not self.trusted() or self.path != f"/{token}/api":
                self.json_body(403, {"error": "Forbidden"})
                return
            if self.headers.get_content_type() != "application/json":
                self.json_body(415, {"error": "Expected application/json"})
                return
            try:
                lengths = self.headers.get_all("Content-Length") or []
                if len(lengths) != 1 or not re.fullmatch(r"[0-9]+", lengths[0]):
                    raise ValueError("Invalid Content-Length")
                size = int(lengths[0])
                if size > MAX_REQUEST:
                    self.json_body(413, {"error": "Request too large"})
                    return
                data = json.loads(self.rfile.read(size).decode("utf-8"))
                result = session.request(data)
                self.json_body(200, result)
            except (Conflict, FileExistsError) as exc:
                self.json_body(409, {"error": str(exc)})
            except (ValueError, OSError, RecursionError) as exc:
                self.json_body(400, {"error": str(exc)})

    server = HTTPServer(("127.0.0.1", port), Handler)
    server.url = f"http://127.0.0.1:{server.server_port}/{token}/"
    return server


def serve(root: Path, source: Path, port=0, open_browser=True):
    with create_server(root, source, port) as server:
        print(server.url, flush=True)
        if open_browser:
            threading.Thread(target=webbrowser.open, args=(server.url,), daemon=True).start()
        with suppress(KeyboardInterrupt):
            server.serve_forever()
