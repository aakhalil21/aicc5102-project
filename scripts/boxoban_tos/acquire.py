"""Acquire the complete official Boxoban snapshot, retaining raw bytes locally."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
COMMIT = "78011d8c86ad423bfb2e1005012393b4c3c24409"
SOURCE = "https://github.com/google-deepmind/boxoban-levels"
URL = f"https://codeload.github.com/google-deepmind/boxoban-levels/zip/{COMMIT}"
RAW = ROOT / "data/boxoban/raw"
ARCHIVE = RAW / f"official_{COMMIT[:8]}.zip"
LEVELS = RAW / "levels"
PROVENANCE = ROOT / "data/boxoban/provenance"
MANIFEST = ROOT / "data/boxoban/file_manifest.json"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def acquire() -> dict:
    RAW.mkdir(parents=True, exist_ok=True)
    if not ARCHIVE.exists() or not zipfile.is_zipfile(ARCHIVE):
        try:
            subprocess.run(["curl.exe", "-L", "-C", "-", "--fail", "--retry", "3",
                            "-o", str(ARCHIVE), URL], check=True)
        except subprocess.CalledProcessError:
            # Codeload may answer 200 rather than 206 for a Range request.
            # Restart that transfer; verified extracted files are still reused.
            fallback = ARCHIVE.with_suffix(".zip.download")
            subprocess.run(["curl.exe", "-L", "--fail", "--retry", "3",
                            "-o", str(fallback), URL], check=True)
            if not zipfile.is_zipfile(fallback):
                raise RuntimeError("Fallback archive transfer incomplete")
            fallback.replace(ARCHIVE)
    if not zipfile.is_zipfile(ARCHIVE):
        raise RuntimeError("Pinned archive is incomplete; retain it and resume download")
    with zipfile.ZipFile(ARCHIVE) as z:
        bad = z.testzip()
        if bad:
            raise RuntimeError(f"Archive CRC failed for {bad}")
        prefix = f"boxoban-levels-{COMMIT}/"
        items = [i for i in z.infolist() if not i.is_dir()]
        if any(not i.filename.startswith(prefix) for i in items):
            raise RuntimeError("Unexpected archive root")
        file_records = []
        for info in items:
            relative = info.filename[len(prefix):]
            if Path(relative).is_absolute() or ".." in Path(relative).parts:
                raise RuntimeError(f"Unsafe archive path: {relative}")
            if relative in ("README.md", "LICENSE", "LICENSE.txt", "CONTRIBUTING.md"):
                target = PROVENANCE / relative
            elif relative.endswith(".txt") and relative.split("/")[0] in ("unfiltered", "medium", "hard"):
                target = LEVELS / relative
            else:
                raise RuntimeError(f"Unexpected official file: {relative}")
            content = z.read(info)
            digest = sha(content)
            if target.exists():
                if sha(target.read_bytes()) != digest:
                    raise RuntimeError(f"Existing raw file differs from pinned source: {relative}")
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = target.with_suffix(target.suffix + ".part")
                temporary.write_bytes(content)
                temporary.replace(target)
            file_records.append({"path": relative, "bytes": len(content), "sha256": digest})
    manifest = {"source_url": SOURCE, "archive_url": URL, "commit": COMMIT,
                "archive_bytes": ARCHIVE.stat().st_size,
                "archive_sha256": sha(ARCHIVE.read_bytes()),
                "license_files": ["LICENSE", "LICENSE.txt"],
                "files": sorted(file_records, key=lambda x: x["path"])}
    if MANIFEST.exists():
        if json.loads(MANIFEST.read_text(encoding="utf-8")) != manifest:
            raise RuntimeError("Existing file manifest differs; inspect without overwriting")
    else:
        MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    m = acquire()
    print("Pinned commit", m["commit"], "archive bytes", m["archive_bytes"],
          "verified files", len(m["files"]))
