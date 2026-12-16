"""Assemble a new release tarball without overwriting an existing release.

Usage: python scripts/package_release.py [--version VERSION]
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO.parent


def assemble(target: Path) -> int:
    target.mkdir()
    included = [
        ("prototype/src", "src"),
        ("prototype/scripts", "scripts"),
        ("prototype/tests", "tests"),
        ("prototype/pyproject.toml", "pyproject.toml"),
        ("prototype/Dockerfile", "Dockerfile"),
        ("spec", "spec"),
        ("paper/archive/v4/aap-paper-v4.tex", "paper/aap-paper-v4.tex"),
        ("paper/archive/v4/AAP-Paper-v4.pdf", "paper/AAP-Paper-v4.pdf"),
        ("LICENSE", "LICENSE"),
    ]
    for src, dst in included:
        source, destination = ROOT / src, target / dst
        if not source.exists():
            print(f"  ! missing (skipped): {src}")
            continue
        if source.is_dir():
            shutil.copytree(source, destination,
                            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".venv"))
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, destination)

    manifest = []
    for file in sorted(target.rglob("*")):
        if file.is_file():
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            manifest.append(f"{digest}  {file.relative_to(target).as_posix()}")
    (target / "MANIFEST.sha256").write_text("\n".join(manifest) + "\n", encoding="utf-8")
    return len(manifest)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", help="new release version (defaults to the project version)")
    args = parser.parse_args()
    version = args.version or tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", version):
        parser.error("--version must be a single release version without path separators")

    release = f"aap-{version}"
    dist = ROOT / "dist"
    archive = dist / f"{release}.tar.gz"
    if archive.exists() or archive.is_symlink():
        parser.error(f"release archive already exists: {archive}; choose an unused version")

    dist.mkdir(exist_ok=True)
    build_cache = ROOT / "scratch" / "build-cache"
    build_cache.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="release-", dir=build_cache) as temporary:
        work = Path(temporary)
        count = assemble(work / release)
        completed_archive = work / archive.name
        subprocess.run(["tar", "czf", str(completed_archive), "-C", str(work), release], check=True)
        # Publish the completed file atomically without replacing another writer's archive.
        try:
            archive.hardlink_to(completed_archive)
        except FileExistsError:
            parser.error(f"release archive already exists: {archive}; choose an unused version")

    print(f"packaged → {archive} ({archive.stat().st_size // 1024} KiB, {count} files checksummed)")


if __name__ == "__main__":
    main()
