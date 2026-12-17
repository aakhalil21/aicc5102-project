"""Boxoban 1M and 3M discovered-state follow-up on the same 60 boards; local BFS only, no Azure calls.

Same structure as ``state_budget.py`` (prepare / evaluate / validate, append-only JSONL, manifest with
hashes, resume that reuses matching saved records and stops on a mismatch). The 100k baseline and the
500k follow-up are read only. Each budget has its own folder, manifest and run files.
"""
from __future__ import annotations

import builtins
from collections import Counter
import json
import os
from pathlib import Path
import platform
import socket
import sys
from time import perf_counter

import psutil

from .acquire import ROOT
from .core import from_rows, replay
from .data import SELECTION
from .evaluate import ORDER, STATUSES, prior_records, source_hash
from .generation import OUT as BASE, read
from .limits import run
from . import state_budget as followup_500k
from .state_budget import sha_file, sha_obj

OUT = ROOT / "results/boxoban/tos_state_budget_large_v1"
ENVIRONMENT = OUT / "environment.json"
BUDGETS = (1_000_000, 3_000_000)          # evaluated in this order
WALL_SECONDS = 900
MEMORY_CAP_CEILING = 8 << 30              # 8 GiB, or 50% of physical RAM if that is smaller
DESIGN = ("Follow-up on the same 60 boards; discovered-state cap raised to 1M / 3M, and wall-time and "
          "memory caps raised (see limits) so the larger budgets can finish.")


# ---------------------------------------------------------------- no-API guard
class AzureCallBlocked(RuntimeError):
    pass


def _blocked(*_args, **_kwargs):
    raise AzureCallBlocked("Large state-budget follow-up is local BFS only; an Azure/API call was attempted")


def install_no_api_guard():
    """Fail loudly if anything in this process tries to build an API client or open a network connection."""
    from scripts.game24_tot_upstream import runner as azure
    azure.azure_client = _blocked
    azure.azure_config = _blocked
    if not getattr(socket.socket.connect, "_boxoban_blocked", False):
        def connect(self, address, *a, **k):
            # Local IPC (e.g. a Jupyter kernel) uses loopback; anything else is refused.
            host = address[0] if isinstance(address, tuple) else address
            if isinstance(host, str) and host in ("127.0.0.1", "::1", "localhost"):
                return original_connect(self, address, *a, **k)
            _blocked()
        original_connect = socket.socket.connect
        connect._boxoban_blocked = True
        socket.socket.connect = connect
    if not getattr(builtins.__import__, "_boxoban_blocked", False):
        original_import = builtins.__import__

        def guarded_import(name, *a, **k):
            if name == "openai" or name.startswith("openai."):
                _blocked()
            return original_import(name, *a, **k)
        guarded_import._boxoban_blocked = True
        builtins.__import__ = guarded_import


# ---------------------------------------------------------------- configuration
def label(budget):
    return f"{budget // 1000}k"


def budget_dir(budget):
    return OUT / f"budget_{label(budget)}"


def manifest_path(budget):
    return budget_dir(budget) / "manifest.json"


def runs_dir(budget):
    return budget_dir(budget) / "runs"


def physical_ram_bytes():
    return psutil.virtual_memory().total


def memory_cap_bytes():
    return min(MEMORY_CAP_CEILING, physical_ram_bytes() // 2)


def followup_500k_checks(selected):
    """Verify the 500k manifest and records exactly as saved, without writing anything."""
    saved = read(followup_500k.MANIFEST)
    if saved != followup_500k.proposed_manifest():   # re-runs the 100k selection/code/run hash checks
        raise RuntimeError("500k follow-up manifest differs from its recomputed configuration")
    if saved["ordered_ids"] != [x["id"] for x in selected]:
        raise RuntimeError("500k board order differs")
    if saved["ordered_board_sha256"] != [x["board_sha256"] for x in selected]:
        raise RuntimeError("500k board hashes differ")
    if saved["selection_sha256"] != sha_file(SELECTION):
        raise RuntimeError("500k selection hash differs")
    manifest_hash = sha_obj(saved)
    run_hashes = {}
    for implementation in ORDER:
        if saved["source_sha256"][implementation] != source_hash(implementation):
            raise RuntimeError(f"500k component hash differs: {implementation}")
        path = followup_500k.RUNS / f"{implementation}.jsonl"
        records = prior_records(path)
        if len(records) != 60 or set(records) != {x["id"] for x in selected}:
            raise RuntimeError(f"500k {implementation} records incomplete")
        for x in selected:
            old = records[x["id"]]
            if (old["manifest_sha256"] != manifest_hash or old["board_sha256"] != x["board_sha256"]
                    or old["source_sha256"] != saved["source_sha256"][implementation]):
                raise RuntimeError(f"500k provenance mismatch: {implementation} {x['id']}")
        run_hashes[implementation] = sha_file(path)
    return saved, run_hashes


def proposed_manifest(budget):
    if budget not in BUDGETS:
        raise ValueError(f"Unknown budget {budget}")
    baseline, selected, baseline_run_hashes = followup_500k.baseline_checks()
    saved_500k, run_hashes_500k = followup_500k_checks(selected)
    ram = physical_ram_bytes()
    return {
        "experiment": "boxoban-tos-state-budget-large-v1",
        "budget_label": label(budget),
        "design": DESIGN,
        "baseline_experiment": baseline["experiment"],
        "baseline_manifest_sha256": sha_file(followup_500k.BASE_MANIFEST),
        "baseline_run_sha256": baseline_run_hashes,
        "followup_500k_experiment": saved_500k["experiment"],
        "followup_500k_manifest_sha256": sha_file(followup_500k.MANIFEST),
        "followup_500k_run_sha256": run_hashes_500k,
        "selection_sha256": sha_file(SELECTION),
        "ordered_ids": [x["id"] for x in selected],
        "ordered_board_sha256": [x["board_sha256"] for x in selected],
        "source_sha256": {i: source_hash(i) for i in ORDER},
        "search_source_sha256": baseline["source_hashes"],
        "search": baseline["search"],
        "state": baseline["state"],
        "validation": baseline["validation"],
        "original_limits": baseline["limits"],
        "limits_500k": saved_500k["new_limits"],
        "limits": {"wall_seconds": WALL_SECONDS, "discovered_states": budget,
                   "worker_process_memory_bytes": memory_cap_bytes()},
        "memory_cap_rule": "8 GiB, or 50% of physical RAM if that is smaller",
        "physical_ram_bytes": ram,
        "timing": baseline["timing"],
        "policy": ("240 independent local searches from original boards, one at a time (no parallel workers), "
                   "reference first then seeds 11/22/33; budgets run 1M then 3M; append every outcome; "
                   "time/memory limits saved as they are; no retry, generation, feedback, pruning or search change"),
        "api_calls": 0,
        "earlier_results_used_only_for_paired_analysis": True,
    }


def environment():
    cpu = platform.processor()
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    import matplotlib
    return {"os": platform.platform(), "machine": platform.machine(), "cpu_model": cpu,
            "cpu_identifier": platform.processor(), "physical_cores": psutil.cpu_count(logical=False),
            "logical_cpus": psutil.cpu_count(logical=True), "physical_ram_bytes": physical_ram_bytes(),
            "physical_ram_gib": round(physical_ram_bytes() / 2**30, 2),
            "python": platform.python_version(), "psutil": psutil.__version__, "matplotlib": matplotlib.__version__,
            "worker_mode": "Windows Job Object process-memory cap; external wall timer; internal discovered-state cap; one search at a time",
            "evaluation_order": {"budgets": [label(b) for b in BUDGETS], "implementations": list(ORDER)}}


def prepare(verbose=False):
    """Verify (or, the first time, write) both budget manifests and environment.json. Offline."""
    configs = {}
    for budget in BUDGETS:
        expected = proposed_manifest(budget)
        path = manifest_path(budget)
        if path.exists():
            if read(path) != expected:
                raise RuntimeError(f"{label(budget)} manifest differs; use a new directory for changed configuration")
        else:
            if budget_dir(budget).exists() and any(budget_dir(budget).iterdir()):
                raise RuntimeError(f"{label(budget)} directory contains records without a manifest")
            budget_dir(budget).mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as f:
                json.dump(expected, f, indent=2)
                f.write("\n")
        configs[budget] = expected
    if not ENVIRONMENT.exists():
        with ENVIRONMENT.open("x", encoding="utf-8") as f:
            json.dump(environment(), f, indent=2)
            f.write("\n")
    if verbose:
        first = configs[BUDGETS[0]]
        print("Physical RAM:", first["physical_ram_bytes"], f"bytes ({first['physical_ram_bytes'] / 2**30:.2f} GiB)")
        print("Worker memory cap chosen:", first["limits"]["worker_process_memory_bytes"],
              f"bytes ({first['limits']['worker_process_memory_bytes'] / 2**30:.2f} GiB)")
        for budget, config in configs.items():
            print(label(budget), "limits:", config["limits"])
    return configs


# ---------------------------------------------------------------- evaluation
def evaluate(budgets=BUDGETS):
    install_no_api_guard()
    configs = prepare(verbose=True)
    selected = read(SELECTION)["evaluation"]
    for budget in budgets:
        config = configs[budget]
        limits = config["limits"]
        manifest_hash = sha_obj(config)
        runs = runs_dir(budget)
        runs.mkdir(parents=True, exist_ok=True)
        for implementation in ORDER:
            path = runs / f"{implementation}.jsonl"
            saved = prior_records(path)
            print(label(budget), implementation, "saved", len(saved), "of", len(selected), flush=True)
            for index, item in enumerate(selected):
                if item["id"] in saved:
                    result = saved[item["id"]]
                    if (result["manifest_sha256"] != manifest_hash or
                            result["source_sha256"] != config["source_sha256"][implementation] or
                            result["board_sha256"] != item["board_sha256"]):
                        raise RuntimeError(f"Incompatible saved result: {label(budget)} {implementation} {item['id']}")
                    continue
                payload = {"mode": "reference" if implementation == "reference" else "generated",
                           "rows": item["rows"], "time_limit_seconds": limits["wall_seconds"],
                           "state_limit": limits["discovered_states"]}
                if implementation != "reference":
                    base = BASE / implementation
                    payload.update(successor_path=str(base / "01_successor_source.py"),
                                   goal_path=str(base / "02_goal_source.py"))
                start = perf_counter()
                try:
                    result = run(payload, time_limit_seconds=limits["wall_seconds"],
                                 memory_limit_bytes=limits["worker_process_memory_bytes"])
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
                          "budget": label(budget), "manifest_sha256": manifest_hash,
                          "source_sha256": config["source_sha256"][implementation],
                          "solution_length": len(result["actions"]) if result.get("status") == "VALID_SOLUTION" else None,
                          **result}
                with path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(record, separators=(",", ":"), ensure_ascii=False) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
                if index % 5 == 0 or record["status"] != "VALID_SOLUTION" or record["worker_wall_seconds"] > 20:
                    rss = record.get("peak_worker_rss_bytes")
                    print(label(budget), implementation, index + 1, item["id"], record["status"],
                          record.get("discovered"), round(record["worker_wall_seconds"], 2),
                          f"{rss / 2**20:.0f} MiB" if rss else "", flush=True)
        print(label(budget), "evaluation complete", flush=True)


def validate_saved_solutions(budget):
    """Independent replay of every saved solution from the original board; returns the valid count."""
    selected = {x["id"]: x for x in read(SELECTION)["evaluation"]}
    total = 0
    for implementation in ORDER:
        records = prior_records(runs_dir(budget) / f"{implementation}.jsonl")
        for puzzle_id, result in records.items():
            if result["status"] == "VALID_SOLUTION":
                valid, final = replay(from_rows(selected[puzzle_id]["rows"]), result["actions"])
                if not valid or list(final[1]) != result["final_boxes"]:
                    raise RuntimeError(f"Independent replay failed: {label(budget)} {implementation} {puzzle_id}")
                if result["solution_length"] != len(result["actions"]):
                    raise RuntimeError(f"Saved solution length differs: {label(budget)} {implementation} {puzzle_id}")
                total += 1
    return total


def validate_all():
    return {label(b): validate_saved_solutions(b) for b in BUDGETS}


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["prepare"]:
        prepare(verbose=True); print("Large-budget configuration verified; offline")
    elif args and args[0] == "evaluate":
        chosen = BUDGETS if len(args) == 1 else tuple(b for b in BUDGETS if label(b) in args[1:])
        if not chosen or len(chosen) != len(args[1:] or BUDGETS):
            raise SystemExit("Use: evaluate [1000k] [3000k]")
        evaluate(chosen)
    elif args == ["validate"]:
        for name, count in validate_all().items():
            print(name, "independently validated saved solutions", count)
    else:
        raise SystemExit("Use: prepare | evaluate [1000k] [3000k] | validate")
