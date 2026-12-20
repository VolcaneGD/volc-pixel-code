"""Exercise an installed Windows VPC wheel in a fresh offline Python environment."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# This guard lives only in the temporary venv. Fail even if a caller swallows an exception.
GUARD = """
import os
import sys

def guard(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        os._exit(93)

sys.addaudithook(guard)
"""


def check(wheels: Path, examples: Path):
    (wheel,) = wheels.glob("volc_pixel_code-*.whl")
    with tempfile.TemporaryDirectory(prefix="vpc offline ") as folder:
        work = Path(folder)
        keys = (
            "SystemRoot",
            "TEMP",
            "TMP",
            "PATH",
            "PROCESSOR_ARCHITECTURE",
            "PROCESSOR_ARCHITEW6432",
        )
        env = {k: os.environ[k] for k in keys if k in os.environ}
        env.update(PYTHONUTF8="1", PIP_CONFIG_FILE=os.devnull)
        scripts = work / "env" / "Scripts"
        python = scripts / "python.exe"

        def execute(*args):
            return subprocess.run(
                args,
                cwd=work,
                env=env,
                check=True,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
            ).stdout

        execute(sys.executable, "-I", "-m", "venv", "env")
        site = work / "env" / "Lib" / "site-packages"
        (site / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
        try:
            execute(python, "-c", "import sys; sys.audit('socket.connect', None, None)")
        except subprocess.CalledProcessError as exc:
            if exc.returncode != 93:
                raise
        else:
            raise RuntimeError("The socket audit guard did not activate")
        execute(
            python,
            "-m",
            "pip",
            "--disable-pip-version-check",
            "install",
            "--no-index",
            "--no-cache-dir",
            "--find-links",
            wheels,
            wheel,
        )
        execute(python, "-m", "pip", "--disable-pip-version-check", "check")
        shutil.copytree(examples, work / "examples")

        def cli(*args):
            result = json.loads(execute(scripts / "vpc.exe", *args, "--json"))
            if result["status"] != "ok":
                raise RuntimeError(result)
            return result

        result = cli("doctor")
        if execute(scripts / "vpc.exe", "--version").strip() != "vpc " + result["version"]:
            raise RuntimeError("CLI version mismatch")
        if result["architecture"].lower() not in {"amd64", "x86_64"}:
            raise RuntimeError("Expected Windows x64")
        if not result["rgba8_roundtrip"] or wheel.name.split("-")[1] != result["version"]:
            raise RuntimeError("Unexpected installed version or PNG self-check result")
        cli("validate", "examples/dew.pasc")
        cli("render", "examples/flame.pasc", "-o", "flame.png")
        edit = cli("edit", "examples/dew.pasc", "examples/smile.json", "-o", "smile.pasc")
        cli("render", "smile.pasc", "-o", "blue.png")
        cli("render", "smile.pasc", "--palette", "examples/ember.pasp", "-o", "red.png")
        cli("import", "blue.png", "-o", "copy.pasc")
        diff = cli("diff", "smile.pasc", "copy.pasc")
        cli("preview", "copy.pasc", "--scale", "16", "-o", "large.png")
        normalized = cli(
            "normalize", "large.png", "--size", "16", "16", "--colors", "8", "-o", "small.pasc"
        )
        cli("decompose", "small.pasc", "-o", "layers.pasc")
        if normalized["colors"] > 8 or cli("diff", "small.pasc", "layers.pasc")["changed_count"]:
            raise RuntimeError("Normalization or layer check failed")
        for kind in ("sheet", "gif", "apng", "sequence"):
            cli("animate", "examples/dew.animation.json", "--format", kind, "-o", "frames-" + kind)
        cli("tile", "examples/dew.pasc", "-o", "tile.png")
        if edit["changed_count"] != 4 or diff["changed_count"] != 0:
            raise RuntimeError("Unexpected pixel differences")
        execute(
            python,
            "-c",
            """
from PIL import Image
from vpc.studio import WEB
if not all((WEB / name).is_file() for name in ("index.html", "style.css", "app.js")):
    raise RuntimeError("Studio files missing")
with Image.open("flame.png") as art, Image.open(WEB / "flame.png") as icon:
    if art.size != (16,16) or icon.size != art.size or art.convert("RGBA").tobytes() != icon.convert("RGBA").tobytes():
        raise RuntimeError("Packaged icon differs from PASC source")
with Image.open('blue.png') as blue, Image.open('red.png') as red, Image.open('large.png') as large:
    if blue.size != (16,16) or red.size != blue.size or blue.tobytes() == red.tobytes():
        raise RuntimeError('Invalid variants')
    if blue.getchannel('A').tobytes() != red.getchannel('A').tobytes():
        raise RuntimeError('Changed transparency')
    if large.size != (256,256) or blue.resize(large.size, Image.Resampling.NEAREST).tobytes() != large.tobytes():
        raise RuntimeError('Invalid preview')
""",
        )
        print(json.dumps(dict(result, changed=4, roundtrip_diff=0, socket_guard=True)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("--examples", type=Path, default=Path("examples"))
    options = parser.parse_args()
    try:
        check(options.wheels.resolve(), options.examples.resolve())
    except subprocess.CalledProcessError as exc:
        print(exc.stderr, file=sys.stderr)
        raise SystemExit(exc.returncode) from exc
