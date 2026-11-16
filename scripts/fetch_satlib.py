"""Download SATLIB archives that are missing from data/satlib/ and check their SHA-256.

The expected hashes come from our saved sample manifest
(results/satlib_tos/satlib_sample_seed42.json), so the file we download must be
byte-for-byte the same file Maryam used. If the hash does not match, the script
stops with an error and does not keep the file.

Source page: https://www.cs.ubc.ca/~hoos/SATLIB/benchm.html
(uniform random 3-SAT section, "uf100-430.tar.gz" etc.)

Usage (from the repo root):
    python scripts/fetch_satlib.py                 # fetch only missing archives
    python scripts/fetch_satlib.py uf100-430       # fetch one group
    python scripts/fetch_satlib.py --check         # only check files already on disk

This script does not call any paid API. It only downloads a public file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

BASE_URL = "https://www.cs.ubc.ca/~hoos/SATLIB/Benchmarks/SAT/RND3SAT/"


def find_repo_root(start: Path | None = None) -> Path:
    """Walk up from start until we find a folder with both data/ and notebooks/."""
    here = (start or Path.cwd()).resolve()
    for folder in [here, *here.parents]:
        if (folder / "data").is_dir() and (folder / "notebooks").is_dir():
            return folder
    # Fall back to the folder above scripts/ (where this file lives).
    return Path(__file__).resolve().parents[1]


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_expected(root: Path) -> dict[str, dict]:
    manifest = root / "results" / "satlib_tos" / "satlib_sample_seed42.json"
    groups = json.loads(manifest.read_text(encoding="utf-8"))["groups"]
    return {name: {"archive": g["archive"], "sha256": g["archive_sha256"]} for name, g in groups.items()}


def download(url: str, target: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "satlib-fetch/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response, open(target, "wb") as out:
        shutil.copyfileobj(response, out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("groups", nargs="*", help="Group names such as uf100-430 (default: every missing archive).")
    parser.add_argument("--check", action="store_true", help="Only check hashes of files on disk; download nothing.")
    args = parser.parse_args()

    root = find_repo_root()
    satlib_dir = root / "data" / "satlib"
    satlib_dir.mkdir(parents=True, exist_ok=True)
    expected = load_expected(root)

    unknown = [g for g in args.groups if g not in expected]
    if unknown:
        print("Unknown group(s):", ", ".join(unknown), "| known:", ", ".join(expected))
        return 2

    wanted = args.groups or list(expected)
    failures = 0
    for group in wanted:
        info = expected[group]
        target = satlib_dir / info["archive"]
        if target.is_file():
            actual = sha256_of(target)
            ok = actual == info["sha256"]
            print(f"{group}: on disk, sha256 {'OK' if ok else 'MISMATCH'} ({actual})")
            failures += 0 if ok else 1
            continue
        if args.check:
            print(f"{group}: MISSING ({target})")
            failures += 1
            continue

        url = BASE_URL + info["archive"]
        print(f"{group}: downloading {url}")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_file = Path(tmp) / info["archive"]
            download(url, tmp_file)
            actual = sha256_of(tmp_file)
            if actual != info["sha256"]:
                print(f"ERROR {group}: SHA-256 mismatch.\n  expected {info['sha256']}\n  got      {actual}\n"
                      "  The file was NOT saved. Do not use a different file for our results.")
                failures += 1
                continue
            shutil.move(str(tmp_file), target)
        print(f"{group}: saved to {target} (sha256 OK)")

    if failures:
        print(f"FAILED: {failures} archive(s) missing or with the wrong hash.")
        return 1
    print("All requested SATLIB archives are present and match the manifest.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
