"""Supplement strict crossword fixtures with a case-aware preservation check."""

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def audit(seed):
    base = ROOT / "results/crosswords/tos_seeded_v1" / f"seed_{seed:02d}"
    check = json.loads((base / "source_check_v2.json").read_text(encoding="utf-8"))
    successor = check["selections"][0]
    work = {"source": str(base / successor["source_file"]), "selection": successor}
    with tempfile.TemporaryDirectory(prefix="seeded_case_audit_") as directory:
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "_worker"],
                              input=json.dumps(work), text=True, capture_output=True,
                              cwd=directory, timeout=10, check=False)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-1000:] or f"worker exit {proc.returncode}")
    result = json.loads(proc.stdout)
    path = base / "case_aware_semantic.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != result:
            raise RuntimeError("Saved case-aware audit differs")
    else:
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def worker(work):
    sys.path.insert(0, str(ROOT / "scripts/crossword_tos_paper"))
    import semantic_audit

    item = work["selection"]
    function = semantic_audit._load(item, work["source"], "successor")
    complete = [list(x) for x in ("aaaaa", "bbbbb", "ccccc", "ddddd", "eeeee")]
    horizontal = [["".join(row)] for row in complete]
    vertical = [["abcde"] for _ in range(5)]
    partial = copy.deepcopy(complete)
    partial[0][0] = None
    before = copy.deepcopy((partial, horizontal, vertical))
    children = function(partial, horizontal, vertical)
    target = [[c.lower() for c in row] for row in complete]
    def normalized(state):
        return [[c.lower() if isinstance(c, str) else c for c in row] for row in state]
    result = {
        "seed": int(Path(work["source"]).parent.name.removeprefix("seed_")),
        "source_sha256": item["source_sha256"],
        "input_unchanged": (partial, horizontal, vertical) == before,
        "one_cell_completion_case_insensitive": any(normalized(x) == target for x in children),
        "changes_filled_letter_ignoring_case": any(
            isinstance(partial[r][c], str) and x[r][c].lower() != partial[r][c].lower()
            for x in children for r in range(5) for c in range(5)
            if partial[r][c] is not None),
        "changes_filled_cell_literal_case": any(
            x[r][c] != partial[r][c]
            for x in children for r in range(5) for c in range(5)
            if partial[r][c] is not None),
        "child_count": len(children),
    }
    return result


if __name__ == "__main__" and sys.argv[1:] == ["_worker"]:
    print(json.dumps(worker(json.loads(sys.stdin.read()))))
elif __name__ == "__main__":
    for seed in (11, 22, 33):
        print(audit(seed))
