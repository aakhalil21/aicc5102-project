"""Check shared data against recorded hashes; no third-party dependencies."""
from pathlib import Path
import csv
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]

def main():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from hash_compare import compare_file, describe

    manifest = json.loads((ROOT / "data/SOURCES.json").read_text())
    errors = []
    for entry in manifest:
        path = ROOT / entry["path"]
        # The raw-byte check decides pass/fail (unchanged).
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            errors.append(entry["path"])
            # Extra, separately labelled info: is it only a line-ending difference?
            print(f"FAIL {entry['path']}: {describe(compare_file(path, entry['sha256']))}")
    if errors:
        raise SystemExit("Missing or changed source files: " + ", ".join(errors))
    with (ROOT / "data/game24/24.csv").open(newline="", encoding="utf-8-sig") as f:
        assert len(list(csv.DictReader(f))) == 1362
    puzzles = json.loads((ROOT / "data/crosswords/mini0505_0_100_5.json").read_text())
    assert len(puzzles) == 20
    with (ROOT / "data/crosswords/crossworld.csv").open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))[1:]
    assert len(rows) == 20
    for row, puzzle in zip(rows, puzzles):
        horizontal, vertical = json.loads(row[0]), json.loads(row[1])
        assert len(horizontal) == len(vertical) == 5
        board = puzzle[1]
        words = ["".join(board[i*5:i*5+5]).lower() for i in range(5)]
        words += ["".join(board[i::5]).lower() for i in range(5)]
        for candidates, gold in zip(horizontal + vertical, words):
            assert len(candidates) == 10 and gold in candidates
    assert len(list((ROOT / "data/blocksworld/blocks_instances").glob("*.pddl"))) == 502
    pool = json.loads((ROOT / "data/prontoqa/example_pool.json").read_text())["example_pool"]
    assert len(pool) == 4000
    print(f"PASS: {len(manifest)} source files match their checksums.")
    print("Game24: 1362; crosswords: 20 with gold coverage; BlocksWorld: 502; PrOntoQA: 4000.")
    print("This checks data integrity, not solver correctness.")

if __name__ == "__main__":
    main()
