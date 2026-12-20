"""Pair an existing VPC wheel with its matching Skill and examples."""

import argparse
import json
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
ASSETS = (
    "LICENSE",
    "CHANGELOG.md",
    "THIRD_PARTY.md",
    "tools/check_offline.py",
    ".agents/skills/pixel-art-code/SKILL.md",
    ".agents/skills/pixel-art-code/scripts/review.py",
    "examples/dew.pasc",
    "examples/flame.pasc",
    "examples/dew.animation.json",
    "examples/smiling.pasc",
    "examples/ember.pasp",
    "examples/fire.pasp",
    "examples/highlight.json",
    "examples/slime-index.pasc",
    "examples/slime.pasc",
    "examples/smile.json",
    "examples/study.pasc",
)


def inspect_licenses(wheels):
    """Report wheel declarations and evidence, without inferring redistribution rights."""
    records = []
    for wheel in sorted(wheels.glob("*.whl")):
        with ZipFile(wheel) as package:
            (path,) = (p for p in package.namelist() if p.endswith(".dist-info/METADATA"))
            meta = BytesParser(policy=policy.default).parsebytes(package.read(path))
            expression = meta.get("License-Expression") or meta.get("License")
            files = meta.get_all("License-File", [])
            if not expression or not files:
                raise ValueError(f"Missing license declaration or document: {wheel.name}")
            prefix = path.removesuffix("METADATA")
            documents = {}
            for name in files:
                candidates = [prefix + "licenses/" + name, prefix + name]
                member = next((p for p in candidates if p in package.namelist()), None)
                if member is None or not (data := package.read(member)).strip():
                    raise ValueError(f"Missing license document: {wheel.name}: {name}")
                documents[member] = sha256(data).hexdigest()
            records.append(
                {
                    "name": meta["Name"],
                    "version": meta["Version"],
                    "license": expression,
                    "wheel": wheel.name,
                    "sha256": sha256(wheel.read_bytes()).hexdigest(),
                    "documents": documents,
                }
            )
    if not records:
        raise ValueError("No wheels to inspect")
    return records


def verify(wheel):
    version = wheel.name.split("-")[1]
    info = f"volc_pixel_code-{version}.dist-info/"
    with ZipFile(wheel) as package:
        metadata = BytesParser().parsebytes(package.read(info + "METADATA"))
        if (
            metadata["Name"] != "volc-pixel-code"
            or metadata["Version"] != version
            or metadata["License-Expression"] != "Apache-2.0"
            or package.read(info + "licenses/LICENSE") != (ROOT / "LICENSE").read_bytes()
            or b"vpc = vpc.cli:main" not in package.read(info + "entry_points.txt").splitlines()
        ):
            raise ValueError("Invalid wheel metadata, license or CLI entry point")
        sources = {
            path.relative_to(ROOT).as_posix()
            for pattern in (
                "*.py",
                "schemas/*.json",
                "web/*.html",
                "web/*.css",
                "web/*.js",
                "web/flame.png",
            )
            for path in (ROOT / "vpc").glob(pattern)
        }
        expected = sources | {
            info + name
            for name in (
                "licenses/LICENSE",
                "METADATA",
                "WHEEL",
                "RECORD",
                "entry_points.txt",
                "top_level.txt",
            )
        }
        if sorted(package.namelist()) != sorted(expected):
            raise ValueError("Missing or unexpected wheel files")
        for name in sources:
            if package.read(name) != (ROOT / name).read_bytes():
                raise ValueError(f"Stale wheel source: {name}")
    return version


def build(wheels, dist=ROOT / "dist"):
    (wheel,) = wheels.glob("volc_pixel_code-*.whl")
    version = verify(wheel)
    payload = wheel.read_bytes()
    assets = {name: (ROOT / name).read_bytes() for name in ASSETS}
    manifest = {
        "version": version,
        "wheel": wheel.name,
        "sha256": sha256(payload).hexdigest(),
        "files": {name: sha256(data).hexdigest() for name, data in assets.items()},
    }
    dist.mkdir(exist_ok=True)
    target = dist / f"volc-pixel-code-{version}-skill-examples.zip"
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as bundle:
        for name, data in assets.items():
            bundle.writestr(name, data)
        bundle.writestr("manifest.json", json.dumps(manifest, indent=2))
    (dist / wheel.name).write_bytes(payload)
    return target


def verify_bundle(bundle, wheel):
    """Check the exact release pair against the checkout before extraction."""
    version = verify(wheel)
    with ZipFile(bundle) as archive:
        if sorted(archive.namelist()) != sorted((*ASSETS, "manifest.json")):
            raise ValueError("Missing, duplicate or unexpected bundle files")
        manifest = json.loads(archive.read("manifest.json"))
        if (
            manifest["version"] != version
            or manifest["wheel"] != wheel.name
            or manifest["sha256"] != sha256(wheel.read_bytes()).hexdigest()
            or set(manifest["files"]) != set(ASSETS)
        ):
            raise ValueError("Release manifest mismatch")
        for name in ASSETS:
            data = archive.read(name)
            if (
                data != (ROOT / name).read_bytes()
                or sha256(data).hexdigest() != manifest["files"][name]
            ):
                raise ValueError(f"Bundle asset mismatch: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("--licenses", action="store_true", help="Print license evidence only")
    options = parser.parse_args()
    if options.licenses:
        print(json.dumps(inspect_licenses(options.wheels), indent=2))
    else:
        target = build(options.wheels)
        (wheel,) = options.wheels.glob("volc_pixel_code-*.whl")
        verify_bundle(target, target.parent / wheel.name)
        print(target.name, wheel.name, sha256(wheel.read_bytes()).hexdigest())
