"""Run the Windows checks locally or in CI without replacing release files."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.build_release import ROOT, build, inspect_licenses, verify_bundle


def run(*args, cwd=ROOT):
    print("+", *args, flush=True)
    subprocess.run(args, cwd=cwd, check=True)


def check(cache):
    paths = ("vpc", "tests", "tools", ".agents/skills/pixel-art-code/scripts")
    run("ruff", "check", "--no-cache", *paths)
    run("ruff", "format", "--check", "--no-cache", *paths)
    python = sys.executable
    run(python, "-m", "vpc", "--help")
    run(python, "-X", "utf8", "-m", "unittest", "discover", "-s", "tests")
    with TemporaryDirectory(prefix="vpc ci ") as tmp:
        work = Path(tmp)
        wheels = work / "wheels"
        options = ["--no-index", "--find-links", cache] if cache else []
        run(
            python,
            "-m",
            "pip",
            "--disable-pip-version-check",
            "wheel",
            "--no-build-isolation",
            "--no-cache-dir",
            "--only-binary",
            ":all:",
            "--wheel-dir",
            wheels,
            *options,
            ".",
        )
        for record in inspect_licenses(wheels):
            print(record["name"], record["version"], record["license"], flush=True)
        dist = work / "dist"
        bundle = build(wheels, dist)
        (wheel,) = dist.glob("*.whl")
        verify_bundle(bundle, wheel)
        shutil.copyfile(wheel, wheels / wheel.name)
        extracted = work / "unpacked"
        with ZipFile(bundle) as archive:
            archive.extractall(extracted)
        run(python, "-X", "utf8", "tools/check_offline.py", wheels, cwd=extracted)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheelhouse", type=Path, help="Local dependency wheels (no index)")
    check(parser.parse_args().wheelhouse)
