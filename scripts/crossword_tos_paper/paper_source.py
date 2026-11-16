"""Find the arXiv source of the ToS paper (2404.11833v3) for the offline tests.

The file is NOT committed (it is the authors' paper source). To get it:
    curl -L -o third_party/tos_paper/tos_2404_11833v3_source.bin https://export.arxiv.org/src/2404.11833v3
See third_party/tos_paper/SOURCES.md for the expected SHA-256.

If the file is missing, tests that need it are skipped with a clear message.
If the file is there but the hash is wrong, the test FAILS (we never compare
against a different paper source by mistake).
"""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
PAPER_SOURCE = REPO_ROOT / "third_party" / "tos_paper" / "tos_2404_11833v3_source.bin"
# The hash recorded when the prompts were first transcribed (published_prompts.json).
EXPECTED_SHA256 = json.loads((HERE / "published_prompts.json").read_text(encoding="utf-8"))["source_archive_sha256"]


def paper_source_or_skip(test_case):
    """Return the path to the paper source, or skip the test if it is not present."""
    if not PAPER_SOURCE.is_file():
        test_case.skipTest(
            f"Paper source not found at {PAPER_SOURCE.relative_to(REPO_ROOT)}. "
            "Download it from https://export.arxiv.org/src/2404.11833v3 (see third_party/tos_paper/SOURCES.md)."
        )
    actual = hashlib.sha256(PAPER_SOURCE.read_bytes()).hexdigest()
    test_case.assertEqual(actual, EXPECTED_SHA256,
                          "Paper source SHA-256 does not match the recorded value; wrong file?")
    return PAPER_SOURCE
