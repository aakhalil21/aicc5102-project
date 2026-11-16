"""Separate Boxoban 500k-state condition; no generation or Azure calls."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter

from .acquire import ROOT
from .core import from_rows, replay
from .data import SELECTION, board_hash
from .evaluate import ORDER, STATUSES, prior_records, source_hash
from .generation import OUT as BASE, MANIFEST as BASE_MANIFEST, canonical, read
from .limits import run

OUT = ROOT / "results/boxoban/tos_state_budget_500k_v1"
MANIFEST = OUT / "manifest.json"
RUNS = OUT / "runs"
NEW_STATE_LIMIT = 500_000


def sha_file(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha_obj(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def baseline_checks():
    baseline = read(BASE_MANIFEST)
    if baseline["limits"] != {"wall_seconds": 30, "discovered_states": 100000,
                              "worker_process_memory_bytes": 1 << 30}:
        raise RuntimeError("Baseline limits differ from the preregistered 30 s / 100k / 1 GiB configuration")
    if sha_file(SELECTION) != baseline["selection_sha256"]:
        # Raw check unchanged; the extra labels only explain the failure.
        from scripts.hash_compare import compare_file, describe
        raise RuntimeError("Baseline selection hash differs (" + describe(compare_file(SELECTION, baseline["selection_sha256"])) + ")")
    for name, digest in baseline["source_hashes"].items():
        if sha_file(ROOT / "scripts/boxoban_tos" / name) != digest:
            raise RuntimeError(f"Baseline code changed: {name}")
    selected = read(SELECTION)["evaluation"]
    if len(selected) != 60 or Counter(x["group"] for x in selected) != {"unfiltered": 20, "medium": 20, "hard": 20}:
        raise RuntimeError("Baseline selected group sizes differ")
    if len({x["board_sha256"] for x in selected}) != 60:
        raise RuntimeError("Baseline selected boards repeat")
    for x in selected:
        if board_hash(x["rows"]) != x["board_sha256"]:
            raise RuntimeError(f"Baseline board content differs: {x['id']}")
    baseline_hash = sha_obj(baseline)
    run_hashes = {}
    for implementation in ORDER:
        path = BASE / "runs" / f"{implementation}.jsonl"
        records = prior_records(path)
        if len(records) != 60 or set(records) != {x["id"] for x in selected}:
            raise RuntimeError(f"Baseline {implementation} records incomplete")
        src = source_hash(implementation)
        for x in selected:
            old = records[x["id"]]
            if (old["manifest_sha256"] != baseline_hash or old["board_sha256"] != x["board_sha256"]
                    or old["source_sha256"] != src):
                raise RuntimeError(f"Baseline provenance mismatch: {implementation} {x['id']}")
        run_hashes[implementation] = sha_file(path)
    return baseline, selected, run_hashes


def proposed_manifest():
    baseline, selected, run_hashes = baseline_checks()
    return {
        "experiment": "boxoban-tos-state-budget-500k-v1",
        "design": "Follow-up on the observed 60-board sample; only discovered-state limit changes",
        "baseline_experiment": baseline["experiment"],
        "baseline_manifest_sha256": sha_file(BASE_MANIFEST),
        "baseline_run_sha256": run_hashes,
        "selection_sha256": sha_file(SELECTION),
        "ordered_ids": [x["id"] for x in selected],
        "ordered_board_sha256": [x["board_sha256"] for x in selected],
        "source_sha256": {i: source_hash(i) for i in ORDER},
        "search_source_sha256": baseline["source_hashes"],
        "search": baseline["search"],
        "state": baseline["state"],
        "validation": baseline["validation"],
        "original_limits": baseline["limits"],
        "new_limits": {**baseline["limits"], "discovered_states": NEW_STATE_LIMIT},
        "timing": baseline["timing"],
        "policy": "240 independent local searches from original boards, reference first then seeds 11/22/33; append every outcome; no retry, generation, feedback, pruning or search change",
        "baseline_results_used_only_for_paired_analysis": True,
    }


def prepare():
    expected = proposed_manifest()
    if MANIFEST.exists():
        if read(MANIFEST) != expected:
            raise RuntimeError("500k comparison manifest differs; use a new directory for changed configuration")
    else:
        if OUT.exists() and any(OUT.iterdir()):
            raise RuntimeError("500k comparison directory contains records without a manifest")
        OUT.mkdir(parents=True, exist_ok=True)
        with MANIFEST.open("x", encoding="utf-8") as f:
            json.dump(expected, f, indent=2)
            f.write("\n")
    return expected


def evaluate():
    config = prepare()
    selected = read(SELECTION)["evaluation"]
    manifest_hash = sha_obj(config)
    RUNS.mkdir(parents=True, exist_ok=True)
    for implementation in ORDER:
        path = RUNS / f"{implementation}.jsonl"
        saved = prior_records(path)
        print(implementation, "saved", len(saved), "of", len(selected), flush=True)
        for index, item in enumerate(selected):
            if item["id"] in saved:
                result = saved[item["id"]]
                if (result["manifest_sha256"] != manifest_hash or
                        result["source_sha256"] != config["source_sha256"][implementation] or
                        result["board_sha256"] != item["board_sha256"]):
                    raise RuntimeError(f"Incompatible saved result: {implementation} {item['id']}")
                continue
            payload = {"mode": "reference" if implementation == "reference" else "generated",
                       "rows": item["rows"], "time_limit_seconds": config["new_limits"]["wall_seconds"],
                       "state_limit": config["new_limits"]["discovered_states"]}
            if implementation != "reference":
                base = BASE / implementation
                payload.update(successor_path=str(base / "01_successor_source.py"),
                               goal_path=str(base / "02_goal_source.py"))
            start = perf_counter()
            try:
                result = run(payload, time_limit_seconds=config["new_limits"]["wall_seconds"],
                             memory_limit_bytes=config["new_limits"]["worker_process_memory_bytes"])
            except Exception as exc:
                result = {"status": "COMPONENT_ERROR", "error_type": type(exc).__name__,
                          "error_message": str(exc)[:500], "worker_wall_seconds": perf_counter() - start,
                          "peak_worker_rss_bytes": None}
            if result["status"] not in STATUSES:
                result = {"status": "COMPONENT_ERROR", "error_type": "UnexpectedWorkerStatus",
                          "worker_status": result.get("status"), "worker_wall_seconds": perf_counter() - start,
                          "peak_worker_rss_bytes": result.get("peak_worker_rss_bytes")}
            record = {"implementation": implementation, "id": item["id"], "group": item["group"],
                      "split": item["split"], "board_sha256": item["board_sha256"],
                      "manifest_sha256": manifest_hash,
                      "source_sha256": config["source_sha256"][implementation], **result}
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, separators=(",", ":"), ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            if index % 5 == 0 or record["status"] not in ("VALID_SOLUTION", "STATE_LIMIT"):
                print(implementation, index + 1, item["group"], record["status"],
                      record.get("discovered"), round(record["worker_wall_seconds"], 2), flush=True)
    print("500k comparison evaluation complete", flush=True)


def validate_saved_solutions():
    selected = {x["id"]: x for x in read(SELECTION)["evaluation"]}
    total = 0
    for implementation in ORDER:
        records = prior_records(RUNS / f"{implementation}.jsonl")
        for puzzle_id, result in records.items():
            if result["status"] == "VALID_SOLUTION":
                valid, final = replay(from_rows(selected[puzzle_id]["rows"]), result["actions"])
                if not valid or list(final[1]) != result["final_boxes"]:
                    raise RuntimeError(f"Independent replay failed: {implementation} {puzzle_id}")
                total += 1
    return total


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["prepare"]:
        prepare(); print("Frozen 500k condition verified; offline")
    elif sys.argv[1:] == ["evaluate"]:
        evaluate()
    elif sys.argv[1:] == ["validate"]:
        print("Independently validated saved solutions", validate_saved_solutions())
    else:
        raise SystemExit("Use: prepare | evaluate | validate")
