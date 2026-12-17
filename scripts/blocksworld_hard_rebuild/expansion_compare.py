"""Compare GBFS expansions of the five hard-set ToS attempts on the problems they all solved. Offline, read-only.

    python -m scripts.blocksworld_hard_rebuild.expansion_compare

It only reads saved run files. It runs no search and makes no model or API calls.

- attempts 1 and 5: results/blocksworld_hard_goal_repair_v1/runs/ours0{1,5}_gbfs.jsonl (after the post-hoc goal-test repair)
- attempts 2-4: results/blocksworld_hard_rebuild_v1/runs/main_seed0/ours0{2,3,4}_gbfs.jsonl

A problem counts as common if all five files have status GOAL_FOUND and valid true for it.
The denominator is the mean of the attempt 2-4 totals. The two ratios are attempt 1 / denominator and attempt 5 / denominator.

Writes results/_derived/blocksworld_hard/gbfs_expansion_compare.csv and .json.
"""
from __future__ import annotations

from . import guard

guard.install()

import csv  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "results/_derived/blocksworld_hard"
OUT_CSV = OUT_DIR / "gbfs_expansion_compare.csv"
OUT_JSON = OUT_DIR / "gbfs_expansion_compare.json"

SOURCES = {
    1: "results/blocksworld_hard_goal_repair_v1/runs/ours01_gbfs.jsonl",
    2: "results/blocksworld_hard_rebuild_v1/runs/main_seed0/ours02_gbfs.jsonl",
    3: "results/blocksworld_hard_rebuild_v1/runs/main_seed0/ours03_gbfs.jsonl",
    4: "results/blocksworld_hard_rebuild_v1/runs/main_seed0/ours04_gbfs.jsonl",
    5: "results/blocksworld_hard_goal_repair_v1/runs/ours05_gbfs.jsonl",
}
BASELINE = (2, 3, 4)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def problem_key(problem_id):
    """Sort instance-12 after instance-2."""
    head, _, num = problem_id.rpartition("-")
    return (head, int(num)) if num.isdigit() else (problem_id, 0)


def load(rel):
    rows = {}
    with open(ROOT / rel, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                if r["problem_id"] in rows:
                    raise ValueError(f"duplicate problem_id {r['problem_id']} in {rel}")
                rows[r["problem_id"]] = r
    return rows


def solved(rows):
    return {pid for pid, r in rows.items() if r.get("status") == "GOAL_FOUND" and r.get("valid") is True}


def compare():
    runs = {a: load(rel) for a, rel in SOURCES.items()}
    common = sorted(set.intersection(*(solved(rows) for rows in runs.values())), key=problem_key)
    for pid in common:
        blocks = {runs[a][pid]["blocks"] for a in runs}
        if len(blocks) != 1:
            raise ValueError(f"block count differs between attempts for {pid}: {blocks}")
    totals = {a: sum(int(runs[a][pid]["expanded"]) for pid in common) for a in runs}
    n = len(common)
    denominator = sum(totals[a] for a in BASELINE) / len(BASELINE)
    table = [
        {"problem_id": pid, "blocks": runs[1][pid]["blocks"],
         **{f"expanded_attempt{a}": int(runs[a][pid]["expanded"]) for a in sorted(runs)}}
        for pid in common
    ]
    summary = {
        "description": "GBFS states expanded by the five hard-set ToS attempts, on the problems all five solved "
                       "(status GOAL_FOUND and valid true). Denominator = mean of the attempt 2-4 totals.",
        "command": "python -m scripts.blocksworld_hard_rebuild.expansion_compare",
        "solved_per_attempt": {str(a): len(solved(runs[a])) for a in sorted(runs)},
        "common_count": n,
        "common_problem_ids": common,
        "total_expanded": {str(a): totals[a] for a in sorted(runs)},
        "mean_expanded": {str(a): round(totals[a] / n, 2) for a in sorted(runs)} if n else {},
        "denominator_attempts": list(BASELINE),
        "denominator_mean_total_attempts_2_4": denominator,
        "ratio_attempt1_vs_2_4": round(totals[1] / denominator, 1),
        "ratio_attempt5_vs_2_4": round(totals[5] / denominator, 1),
        "sources": {str(a): {"path": rel, "sha256": sha256(ROOT / rel)} for a, rel in SOURCES.items()},
    }
    return table, summary


def write(table, summary):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(table)
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")


def main():
    table, summary = compare()
    write(table, summary)
    print(f"common problems: {summary['common_count']}")
    print("total expanded:", summary["total_expanded"])
    print(f"denominator (mean of attempts 2-4): {summary['denominator_mean_total_attempts_2_4']}")
    print(f"ratio attempt 1: {summary['ratio_attempt1_vs_2_4']}, attempt 5: {summary['ratio_attempt5_vs_2_4']}")
    print(f"wrote {OUT_CSV.relative_to(ROOT).as_posix()} and {OUT_JSON.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
