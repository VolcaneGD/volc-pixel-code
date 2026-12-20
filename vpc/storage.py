"""Bounded local files and per-file atomic publication."""

import os
import tempfile
from pathlib import Path, PureWindowsPath

MAX_BYTES = 64 * 1024 * 1024
MAX_SIDE = 4096
MAX_CELLS = 16_000_000


def check_size(width, height, count=1):
    if type(width) is not int or type(height) is not int or min(width, height) < 1:
        raise ValueError("DIMENSION_MISMATCH: expected positive integer dimensions")
    if max(width, height) > MAX_SIDE or width * height * count > MAX_CELLS:
        raise ValueError("LIMIT_EXCEEDED: maximum 4096 per side, 16000000 total cells")


def local(root: Path, path: Path) -> Path:
    # Check Windows network/device paths before resolving or opening them.
    if str(path).startswith(("\\\\", "//")) or ":" in str(path)[len(path.drive) :]:
        raise ValueError(f"PATH_OUTSIDE_PROJECT: {path}")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"PATH_OUTSIDE_PROJECT: {path}")
    return resolved


def reference(root, base, value):
    if PureWindowsPath(value).anchor or ":" in value:
        raise ValueError(f"PATH_OUTSIDE_PROJECT: {value}")
    return local(root, base / value)


def read_bytes(path):
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"LIMIT_EXCEEDED: {path} exceeds 64 MiB")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"LIMIT_EXCEEDED: {path} exceeds 64 MiB")
    return data


def check_output(path, force):
    if path.is_dir() or (path.exists() and not force):
        raise FileExistsError(f"OUTPUT_EXISTS: {path}")


def save(path, data, force=False):
    check_output(path, force)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        if force:
            os.replace(temporary, path)
        elif os.name == "nt":
            os.rename(temporary, path)  # Windows refuses an existing destination.
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
