"""Compare a file's SHA-256 with a recorded value, and say if only line endings differ.

The raw-byte check is always the real check. We only ADD a second, clearly
labelled answer (normalised_text_match) so that, when a raw check fails, we can
see whether the reason is just CRLF vs LF line endings (Windows vs macOS/Linux
checkouts) or a real content change. A normalised match never turns a failed
raw check into a pass.
"""
import hashlib
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compare_bytes(data: bytes, expected: str) -> dict:
    raw_match = sha256_bytes(data) == expected
    lf = data.replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")
    normalised_match = raw_match or expected in (sha256_bytes(lf), sha256_bytes(crlf))
    return {"raw_sha256_match": raw_match, "normalised_text_match": normalised_match}


def compare_file(path, expected: str) -> dict:
    path = Path(path)
    if not path.is_file():
        return {"raw_sha256_match": False, "normalised_text_match": False, "missing": True}
    return compare_bytes(path.read_bytes(), expected)


def describe(result: dict) -> str:
    if result.get("missing"):
        return "file missing"
    text = f"raw_sha256_match={result['raw_sha256_match']}, normalised_text_match={result['normalised_text_match']}"
    if not result["raw_sha256_match"] and result["normalised_text_match"]:
        text += " (only line endings differ; see .gitattributes and REPAIR_REPORT)"
    return text
