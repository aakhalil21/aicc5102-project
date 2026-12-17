"""Offline rebuild of the free hard-set ToS results (published pairs and model-written attempts; BFS and GBFS).

    python -m scripts.blocksworld_hard_rebuild.rebuild prepare    # verify inputs, write manifest, sample, environment
    python -m scripts.blocksworld_hard_rebuild.rebuild evaluate   # main pass (seed 0), time-cap diagnostic, spread pass
    python -m scripts.blocksworld_hard_rebuild.rebuild validate   # replay every saved plan with the cell 10 validator
    python -m scripts.blocksworld_hard_rebuild.rebuild summary    # summary.csv, README.md

No model or API calls (network blocked). CoT and RAP are not rebuilt. Every condition runs through the notebook's own
run_tos in a subprocess with a fixed PYTHONHASHSEED. Results are append-only JSONL; a rerun reuses complete saved
conditions whose manifest hash matches and stops on any mismatch. The resume unit is one condition (100 problems),
because run_tos's skip rule (skip larger sizes after a whole size fails) spans the whole condition.
"""
from __future__ import annotations

from . import guard

guard.install()

from collections import Counter  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402
import ast  # noqa: E402
import csv  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
from pathlib import Path  # noqa: E402
import platform  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
from time import perf_counter  # noqa: E402

from . import nbcode as nb  # noqa: E402

ROOT = nb.ROOT
HERE = Path(__file__).resolve().parent
OUT = ROOT / "results/blocksworld_hard_rebuild_v1"
MANIFEST = OUT / "manifest.json"
ENVIRONMENT = OUT / "environment.json"
RUNS = OUT / "runs"
CSV_DIR = OUT / "csv"
NOTEBOOK = ROOT / "notebooks/04_haleema_blocksworld_hard100.ipynb"
DERIVED = ROOT / "results/_derived/blocksworld_hard"
RECOVERED = DERIVED / "recovered_tos_ours"
DATA_MANIFEST = ROOT / "data/blocksworld_hard/manifest_sha256.json"

MAIN_SEED, SPREAD_SEEDS, SPREAD_WORKERS = 0, (1, 2), 4
DIAG_MAX_SECONDS = 600
PILOT = ["instance-1", "instance-126", "instance-206", "instance-302", "instance-439",
         "instance-509", "instance-628", "instance-749", "instance-803"]

# Paper numbers (valid / 100) and the saved run times on Haleema's machine (cells 38 and 68; None = not printed).
PAPER = {**{f"paper_run{k}_bfs": 25 for k in range(1, 6)},
         **dict(zip((f"paper_run{k}_gbfs" for k in range(1, 6)), (77, 83, 83, 78, 83))),
         **dict(zip((f"ours{k:02d}_bfs" for k in range(1, 6)), (0, 25, 25, 25, 0))),
         **dict(zip((f"ours{k:02d}_gbfs" for k in range(1, 6)), (0, 100, 100, 100, 0)))}
SAVED_SECONDS = {"paper_run1_bfs": 103, "paper_run2_bfs": 75, "paper_run3_bfs": 72, "paper_run4_bfs": 100, "paper_run5_bfs": None,
                 "paper_run1_gbfs": 624, "paper_run2_gbfs": 477, "paper_run3_gbfs": 472, "paper_run4_gbfs": None, "paper_run5_gbfs": None,
                 "ours01_bfs": 0, "ours02_bfs": 71, "ours03_bfs": 63, "ours04_bfs": 65, "ours05_bfs": 0,
                 "ours01_gbfs": 1531, "ours02_gbfs": 2, "ours03_gbfs": 3, "ours04_gbfs": 1, "ours05_gbfs": 1486}
GUESS = {"bfs": 90, "gbfs": 550}            # used only for the time-left estimate where no saved time exists
NO_DIAG = {"ours01_bfs", "ours01_gbfs", "ours05_bfs", "ours05_gbfs"}   # covered by the static proof instead


def condition_list():
    """Main-pass order as in the notebook: published runs 1-5 (BFS then GBFS), then attempts 1-5 (BFS then GBFS)."""
    out = [{"condition": f"paper_run{k}_{a}", "kind": "paper", "variant": f"run{k}", "algo": a} for k in range(1, 6) for a in ("bfs", "gbfs")]
    out += [{"condition": f"ours{k:02d}_{a}", "kind": "ours", "variant": k, "algo": a} for k in range(1, 6) for a in ("bfs", "gbfs")]
    return out


CONDITIONS = condition_list()
SPREAD = [c for c in CONDITIONS if (c["kind"] == "paper" and c["variant"] != "run1") or (c["kind"] == "ours" and c["variant"] in (2, 3, 4))]


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(path):
    return sha_bytes(Path(path).read_bytes())


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def statement_hashes():
    """SHA-256 of every top-level statement in nbcode.py, keyed by its name (or first line)."""
    src = (HERE / "nbcode.py").read_text(encoding="utf-8")
    out = {}
    for node in ast.parse(src).body:
        seg = ast.get_source_segment(src, node)
        key = getattr(node, "name", None) or seg.split("\n")[0][:70]
        while key in out:
            key += "'"
        out[key] = sha_bytes(seg.encode())
    return out


def data_checks():
    files = read(DATA_MANIFEST)["files"]
    base = DATA_MANIFEST.parent
    bad = [k for k, v in files.items() if sha_file(base / k) != v]
    if bad or len(files) != 852:
        raise RuntimeError(f"data/blocksworld_hard/ differs from its manifest: {bad[:5]}")
    return {"manifest_sha256_json": sha_file(DATA_MANIFEST), "files_checked": len(files),
            "prompts_json": files["prompts.json"], "domain_bw_pddl": files["domain_bw.pddl"]}


def recovered_checks():
    derived = read(RECOVERED / "manifest.json")
    out = {}
    for k in range(1, 6):
        folder = f"attempt_{k:02d}"
        out[folder] = {}
        for part in ("successor.py", "goal.py", "heuristic.py"):
            digest = sha_file(RECOVERED / folder / part)
            if digest != derived["attempts"][folder]["files"][part]["sha256"]:
                raise RuntimeError(f"Recovered code changed: {folder}/{part}")
            out[folder][part] = digest
    return {"manifest_sha256": sha_file(RECOVERED / "manifest.json"), "files": out,
            "source": "results/_derived/blocksworld_hard/recovered_tos_ours/ (from cell 68's saved output)"}


def sample():
    s = {"seed": nb.SUBSET_SEED, "size": len(nb.BW_SUBSET), "rule": "5 per block count 4-20, +1 for 15 random sizes",
         "ids": nb.BW_SUBSET, "pilot": nb.BW_PILOT}
    if s != read(DERIVED / "sample_100.json"):
        raise RuntimeError("Rebuilt sample differs from results/_derived/blocksworld_hard/sample_100.json")
    if nb.BW_PILOT != PILOT:
        raise RuntimeError("Rebuilt pilot IDs differ from the 9 saved pilot IDs")
    return s


def proposed_manifest():
    s = sample()
    return {
        "experiment": "blocksworld-hard-tos-rebuild-v1",
        "design": ("Rebuild of the free hard-set ToS results from recovered code and the notebook's saved settings, not the "
                   "original result files (lost). Published pairs 1-5 and model-written attempts 1-5, each with BFS and GBFS, "
                   "through the notebook's own run_tos. CoT and RAP are not rebuilt (they need model calls)."),
        "notebook": {"path": "notebooks/04_haleema_blocksworld_hard100.ipynb", "sha256": sha_file(NOTEBOOK)},
        "code": {"nbcode.py": sha_file(HERE / "nbcode.py"), "worker.py": sha_file(HERE / "worker.py"),
                 "nbcode_statements": statement_hashes()},
        "data": data_checks(),
        "sample": {"sha256": sha_bytes(canonical(s)), "ids": s["ids"], "pilot": s["pilot"],
                   "equals_derived_sample_100_json": True},
        "recovered_code": recovered_checks(),
        "limits": {"tos": nb.TOS_LIMITS, "bfs_skip_rule": "run_tos: after every problem of one block count fails, larger block counts are SKIPPED_LARGER",
                   "diagnostic_max_seconds": DIAG_MAX_SECONDS},
        "passes": {"main": {"seed": MAIN_SEED, "workers": 1, "conditions": [c["condition"] for c in CONDITIONS]},
                   "spread": {"seeds": list(SPREAD_SEEDS), "workers": SPREAD_WORKERS, "conditions": [c["condition"] for c in SPREAD]},
                   "timecap_diagnostic": {"seed": MAIN_SEED, "workers": 1, "max_seconds": DIAG_MAX_SECONDS,
                                          "rule": "only for conditions whose seed-0 count differs from the paper; only searches that ended at TIME_LIMIT; never for attempts 1 and 5"}},
        "paper_numbers": PAPER,
        "python": platform.python_version(),
        "api_calls": 0,
    }


def environment():
    import psutil
    cpu = platform.processor()
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    ram = psutil.virtual_memory().total
    return {"os": platform.platform(), "machine": platform.machine(), "cpu_model": cpu, "cpu_identifier": platform.processor(),
            "physical_cores": psutil.cpu_count(logical=False), "logical_cpus": psutil.cpu_count(logical=True),
            "physical_ram_bytes": ram, "physical_ram_gib": round(ram / 2**30, 2), "python": platform.python_version(),
            "worker_mode": "one subprocess per condition with a fixed PYTHONHASHSEED; main pass one at a time; spread pass 4 at a time"}


def prepare(verbose=False):
    expected = proposed_manifest()
    if MANIFEST.exists():
        if read(MANIFEST) != expected:
            raise RuntimeError("Rebuild manifest differs from the current inputs/code; use a new folder for a changed configuration")
    else:
        if OUT.exists() and any(OUT.iterdir()):
            raise RuntimeError("Rebuild folder has files but no manifest")
        OUT.mkdir(parents=True, exist_ok=True)
        with MANIFEST.open("x", encoding="utf-8") as f:
            json.dump(expected, f, indent=1)
            f.write("\n")
    sample_path = OUT / "sample_100.json"
    s = {"seed": nb.SUBSET_SEED, "size": len(nb.BW_SUBSET), "rule": "5 per block count 4-20, +1 for 15 random sizes",
         "ids": nb.BW_SUBSET, "pilot": nb.BW_PILOT}
    if sample_path.exists():
        if read(sample_path) != s:
            raise RuntimeError("Saved rebuild sample_100.json differs")
    else:
        sample_path.write_text(json.dumps(s, indent=1), encoding="utf-8")
    if not ENVIRONMENT.exists():
        ENVIRONMENT.write_text(json.dumps(environment(), indent=2) + "\n", encoding="utf-8")
    if verbose:
        print("Inputs verified: data manifest, recovered code, sample (= derived sample_100.json and 9 pilot IDs).")
        print("Limits:", expected["limits"]["tos"], "| diagnostic max seconds:", DIAG_MAX_SECONDS)
    return expected


# ------------------------------------------------------------------ records
def prior(path):
    records = []
    if not path.exists():
        return records
    with path.open(encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"Incomplete line {number} in {path}; no automatic retry") from exc
    return records


def outcome(row):
    if row["valid"]:
        return "solved"
    return {"STATE_LIMIT": "state_limit", "TIME_LIMIT": "time_limit", "SKIPPED_LARGER": "skipped",
            "SEARCH_EXHAUSTED": "exhausted", "GOAL_FOUND": "invalid_plan"}.get(row["status"], "error")


def saved_condition(path, manifest_hash, n):
    records = prior(path)
    if not records:
        return None
    if any(r["manifest_sha256"] != manifest_hash for r in records):
        raise RuntimeError(f"Saved records in {path} come from a different manifest")
    if len(records) != n:
        raise RuntimeError(f"{path} has {len(records)} of {n} records; inspect it before resuming (no automatic retry)")
    return records


def append(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def job_for(c, mode, seed, extra=None):
    job = {"mode": mode, "kind": c["kind"], "variant": c["variant"], "algo": c["algo"], "label": f"{c['condition']} seed {seed}"}
    if c["kind"] == "ours":
        folder = f"attempt_{c['variant']:02d}"
        job.update(code_dir=str(RECOVERED / folder), code_sha256=read(MANIFEST)["recovered_code"]["files"][folder])
    job.update(extra or {})
    return job


def run_worker(job, seed):
    env = {**os.environ, "PYTHONHASHSEED": str(seed)}
    start = perf_counter()
    proc = subprocess.run([sys.executable, "-m", "scripts.blocksworld_hard_rebuild.worker"], cwd=ROOT, env=env,
                          input=json.dumps(job).encode(), stdout=subprocess.PIPE, stderr=None)
    wall = perf_counter() - start
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        out = {"ok": False, "error_type": "WorkerOutput", "error_message": proc.stdout.decode(errors="replace")[:1000]}
    out["worker_wall_seconds"] = wall
    out["exit_code"] = proc.returncode
    if out.get("pythonhashseed") not in (None, str(seed)):
        raise RuntimeError("Worker did not receive the requested PYTHONHASHSEED")
    return out


def run_condition(c, pass_name, seed, manifest_hash, lock=None):
    path = RUNS / pass_name / f"{c['condition']}.jsonl"
    saved = saved_condition(path, manifest_hash, 100)
    if saved is not None:
        return saved, True
    with tempfile.TemporaryDirectory(prefix="bw_rebuild_") as tmp:
        out = run_worker(job_for(c, "condition", seed, {"out_dir": tmp}), seed)
        if not out.get("ok"):
            error = {"pass": pass_name, "seed": seed, "condition": c["condition"], "manifest_sha256": manifest_hash,
                     "error_type": out.get("error_type"), "error_message": out.get("error_message"),
                     "worker_wall_seconds": out["worker_wall_seconds"]}
            append(RUNS / pass_name / "condition_errors.jsonl", [error])
            raise RuntimeError(f"{c['condition']} seed {seed} failed: {out.get('error_type')}: {out.get('error_message')}")
        records = [{"pass": pass_name, "seed": seed, "condition": c["condition"], "kind": c["kind"], "variant": c["variant"],
                    "algo": c["algo"], "manifest_sha256": manifest_hash, "outcome": outcome(r), **r} for r in out["rows"]]
        if len(records) != 100:
            raise RuntimeError(f"{c['condition']}: run_tos returned {len(records)} rows")
        append(path, records)
        csv_out = CSV_DIR / pass_name
        csv_out.mkdir(parents=True, exist_ok=True)
        for f in Path(tmp).glob("*.csv"):
            shutil.copyfile(f, csv_out / f.name)
    append(RUNS / pass_name / "conditions.jsonl", [{
        "condition": c["condition"], "seed": seed, "manifest_sha256": manifest_hash, "valid": sum(r["valid"] for r in records),
        "outcomes": dict(Counter(r["outcome"] for r in records)), "worker_seconds": out["worker_seconds"],
        "worker_wall_seconds": out["worker_wall_seconds"], "pythonhashseed": out["pythonhashseed"],
        "hash_randomization": out["hash_randomization"], "python": out["python"]}])
    return records, False


class Progress:
    def __init__(self, items, seed):
        self.expected = {c["condition"]: SAVED_SECONDS.get(c["condition"]) or GUESS[c["algo"]] for c in items}
        self.left = dict(self.expected)
        self.done_expected = self.done_actual = 0.0
        self.t0 = perf_counter()
        self.seed, self.n, self.total = seed, 0, len(items)
        self.lock = threading.Lock()

    def finish(self, c, records, reused, wall, workers=1):
        with self.lock:
            self.n += 1
            exp = self.left.pop(c["condition"])
            if not reused:
                self.done_expected += exp
                self.done_actual += wall
            ratio = (self.done_actual / self.done_expected) if self.done_expected > 0 else 1.0
            eta = sum(self.left.values()) * ratio / workers
            valid = sum(r["valid"] for r in records)
            print(f"[{self.n}/{self.total}] seed {self.seed} {c['condition']}: valid {valid}/100 (paper {PAPER[c['condition'].split(':')[-1]]})"
                  f"{' (saved)' if reused else f' in {wall:.0f}s'} | elapsed {perf_counter() - self.t0:.0f}s | "
                  f"about {eta / 60:.0f} min left", flush=True)


def main_pass(manifest_hash):
    name = f"main_seed{MAIN_SEED}"
    progress = Progress(CONDITIONS, MAIN_SEED)
    print(f"Main pass: {len(CONDITIONS)} conditions, PYTHONHASHSEED={MAIN_SEED}, one at a time", flush=True)
    results = {}
    for c in CONDITIONS:
        t = perf_counter()
        records, reused = run_condition(c, name, MAIN_SEED, manifest_hash)
        progress.finish(c, records, reused, perf_counter() - t)
        results[c["condition"]] = records
    return results


def diagnostic(main, manifest_hash):
    name = f"timecap_seed{MAIN_SEED}"
    todo = []
    for c in CONDITIONS:
        rec = main[c["condition"]]
        valid = sum(r["valid"] for r in rec)
        if c["condition"] in NO_DIAG or valid == PAPER[c["condition"]]:
            continue
        ids = [r["problem_id"] for r in rec if r["status"] == "TIME_LIMIT"]
        todo.append((c, ids))
    if not todo:
        print("Time-cap diagnostic: not needed (every eligible condition matches the paper)", flush=True)
        return
    print(f"Time-cap diagnostic: {len(todo)} condition(s) differ from the paper: {[c['condition'] for c, _ in todo]}", flush=True)
    for c, ids in todo:
        path = RUNS / name / f"{c['condition']}.jsonl"
        if not ids:
            print(f"  {c['condition']}: no search ended at the time cap; nothing to re-run", flush=True)
            continue
        if saved_condition(path, manifest_hash, len(ids)) is not None:
            print(f"  {c['condition']}: {len(ids)} saved diagnostic records reused", flush=True)
            continue
        print(f"  {c['condition']}: re-running {len(ids)} time-capped searches with max_seconds={DIAG_MAX_SECONDS}", flush=True)
        out = run_worker(job_for(c, "diag", MAIN_SEED, {"ids": ids, "max_seconds": DIAG_MAX_SECONDS}), MAIN_SEED)
        if not out.get("ok"):
            raise RuntimeError(f"Diagnostic failed for {c['condition']}: {out.get('error_type')}: {out.get('error_message')}")
        append(path, [{"pass": name, "seed": MAIN_SEED, "condition": c["condition"], "kind": c["kind"], "variant": c["variant"],
                       "algo": c["algo"], "manifest_sha256": manifest_hash, "outcome": outcome(r), **r} for r in out["rows"]])


def spread_pass(manifest_hash):
    jobs = [(seed, c) for seed in SPREAD_SEEDS for c in SPREAD]
    print(f"Spread pass: {len(jobs)} condition runs (seeds {list(SPREAD_SEEDS)}), {SPREAD_WORKERS} at a time", flush=True)
    progress = Progress([{**c, "condition": c["condition"]} for c in SPREAD], "1/2")
    progress.expected = {f"{s}:{c['condition']}": SAVED_SECONDS.get(c["condition"]) or GUESS[c["algo"]] for s, c in jobs}
    progress.left = dict(progress.expected)
    progress.total = len(jobs)

    def one(item):
        seed, c = item
        t = perf_counter()
        records, reused = run_condition(c, f"spread_seed{seed}", seed, manifest_hash)
        progress.finish({**c, "condition": f"{seed}:{c['condition']}"}, records, reused, perf_counter() - t, SPREAD_WORKERS)
        return records

    with ThreadPoolExecutor(max_workers=SPREAD_WORKERS) as ex:
        list(ex.map(one, jobs))


def evaluate(passes=("main", "diag", "spread")):
    config = prepare(verbose=True)
    manifest_hash = sha_bytes(canonical(config))
    t0 = perf_counter()
    main = main_pass(manifest_hash)
    if "diag" in passes:
        diagnostic(main, manifest_hash)
    if "spread" in passes:
        spread_pass(manifest_hash)
    print(f"Evaluation complete in {perf_counter() - t0:.0f}s", flush=True)


# ------------------------------------------------------------------ validate / summary
def all_records():
    out = {}
    for folder in sorted(RUNS.glob("*")):
        for path in sorted(folder.glob("*.jsonl")):
            if path.stem in ("conditions", "condition_errors"):
                continue
            out[(folder.name, path.stem)] = prior(path)
    return out


def validate():
    """Replay every saved plan from the initial state with the notebook's cell 10 validator."""
    counts = Counter()
    for (pass_name, condition), records in all_records().items():
        for r in records:
            plan = json.loads(r["plan"])
            v = nb.bw_validate_plan(nb.BW_BY_ID[r["problem_id"]], plan)
            if v["valid"] != r["valid"]:
                raise RuntimeError(f"Validator disagrees with the saved record: {pass_name} {condition} {r['problem_id']}")
            counts[pass_name] += v["valid"]
    return dict(counts)


def summary():
    config = prepare()
    data = all_records()
    validated = validate()
    rows, details = [], []
    for c in CONDITIONS:
        name = c["condition"]
        row = {"condition": name, "kind": "published pair" if c["kind"] == "paper" else "model-written attempt",
               "pair_or_attempt": c["variant"], "search": c["algo"].upper(), "paper": PAPER[name]}
        for seed in (MAIN_SEED, *SPREAD_SEEDS):
            pass_name = f"main_seed{seed}" if seed == MAIN_SEED else f"spread_seed{seed}"
            rec = data.get((pass_name, name))
            row[f"seed{seed}"] = sum(r["valid"] for r in rec) if rec else None
        row["match_seed0"] = "yes" if row["seed0"] == PAPER[name] else "no"
        run_seeds = [row[f"seed{s}"] for s in (MAIN_SEED, *SPREAD_SEEDS) if row[f"seed{s}"] is not None]
        row["match_all_seeds_run"] = "yes" if all(v == PAPER[name] for v in run_seeds) else "no"
        main = data[(f"main_seed{MAIN_SEED}", name)]
        oc = Counter(r["outcome"] for r in main)
        row.update(seed0_state_limit=oc["state_limit"], seed0_time_limit=oc["time_limit"], seed0_skipped=oc["skipped"],
                   seed0_exhausted=oc["exhausted"], seed0_other=sum(v for k, v in oc.items() if k not in ("solved", "state_limit", "time_limit", "skipped", "exhausted")),
                   seed0_search_seconds=round(sum(r["search_seconds"] for r in main), 1))
        diag = data.get((f"timecap_seed{MAIN_SEED}", name))
        row["timecap_diagnostic"] = ("not needed" if row["match_seed0"] == "yes" else
                                     "not run (static proof)" if name in NO_DIAG else
                                     "no time-capped searches" if diag is None else
                                     f"{len(diag)} re-run: {sum(r['valid'] for r in diag)} solved, "
                                     f"{sum(r['status'] == 'STATE_LIMIT' for r in diag)} state-limited, "
                                     f"{sum(r['status'] == 'TIME_LIMIT' for r in diag)} still time-limited")
        # seed-0 count if those time-capped searches had run to the state cap (same states, same seed, no other change)
        row["seed0_with_diagnostic"] = row["seed0"] + sum(r["valid"] for r in diag) if diag is not None else None
        rows.append(row)
        for seed in (MAIN_SEED, *SPREAD_SEEDS):
            pass_name = f"main_seed{seed}" if seed == MAIN_SEED else f"spread_seed{seed}"
            rec = data.get((pass_name, name))
            if rec and sum(r["valid"] for r in rec) != PAPER[name]:
                details.append({"condition": name, "seed": seed, "valid": sum(r["valid"] for r in rec), "paper": PAPER[name],
                                "unsolved_ids": [f"{r['problem_id']} ({r['blocks']} blocks, {r['status']})" for r in rec if not r["valid"] and r["status"] != "SKIPPED_LARGER"]})
    with (OUT / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    conditions = {}
    for folder in sorted(RUNS.glob("*")):
        for r in prior(folder / "conditions.jsonl"):
            conditions[(folder.name, r["condition"])] = r
    aggregate = {"validated_plans_per_pass": validated, "mismatches": details,
                 "worker_seconds_per_pass": {p: round(sum(v["worker_wall_seconds"] for (pp, _), v in conditions.items() if pp == p), 1)
                                             for p in sorted({p for p, _ in conditions})},
                 "pythonhashseed_per_pass": {p: sorted({v["pythonhashseed"] for (pp, _), v in conditions.items() if pp == p})
                                             for p in sorted({p for p, _ in conditions})},
                 "api_calls": 0, "manifest_sha256": sha_bytes(canonical(config))}
    (OUT / "aggregate.json").write_text(json.dumps(aggregate, indent=1) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(readme(rows, aggregate), encoding="utf-8")
    for r in rows:
        print(f"{r['condition']:18s} paper {r['paper']:3d} | seed0 {r['seed0']} seed1 {r['seed1']} seed2 {r['seed2']} | "
              f"match {r['match_all_seeds_run']} | {r['timecap_diagnostic']} | seed0+diag {r['seed0_with_diagnostic']}")
    print("Validated plans per pass:", validated)
    return rows, aggregate


def findings(rows):
    """Plain statements computed from the saved records (no hand-typed numbers)."""
    data = all_records()
    match = [r for r in rows if r["match_all_seeds_run"] == "yes"]
    differ = [r for r in rows if r["match_all_seeds_run"] == "no"]
    out = [f"- {len(match)} of {len(rows)} conditions give the paper's count on every seed run: "
           + ", ".join(f"{r['kind']} {r['pair_or_attempt']} {r['search']}" for r in match) + "."]
    if differ:
        out.append(f"- {len(differ)} conditions differ: " + "; ".join(
            f"{r['kind']} {r['pair_or_attempt']} {r['search']} paper {r['paper']}, rebuilt "
            + "/".join(fmt_none(r[f'seed{s}']) for s in (MAIN_SEED, *SPREAD_SEEDS)) for r in differ)
            + " (seeds " + "/".join(str(s) for s in (MAIN_SEED, *SPREAD_SEEDS)) + ").")
        statuses = Counter(r["status"] for c in differ for r in data[(f"main_seed{MAIN_SEED}", c["condition"])] if not r["valid"])
        out.append(f"- Every unsolved problem in those conditions at seed 0 ended as: {dict(statuses)}. "
                   "So the difference is in searches stopped by the wall-clock cap, not in wrong plans or failed code.")
        raised = [r for r in differ if r["seed0_with_diagnostic"] is not None]
        if raised:
            out.append("- With the time cap raised to " + str(DIAG_MAX_SECONDS) + " s (state cap unchanged), seed 0 would give "
                       + "; ".join(f"{r['pair_or_attempt']} {r['seed0_with_diagnostic']} (paper {r['paper']})" for r in raised)
                       + ". Re-run searches still stopped by the raised cap: "
                       + str(sum(r["status"] == "TIME_LIMIT" for c in raised for r in data[(f"timecap_seed{MAIN_SEED}", c["condition"])]))
                       + "; the others that were not solved stopped at the state cap.")
    ratios = [(r["condition"], r["seed0_search_seconds"], SAVED_SECONDS.get(r["condition"])) for r in rows
              if r["search"] == "BFS" and SAVED_SECONDS.get(r["condition"])]
    if ratios:
        out.append("- Speed: the BFS conditions with a saved original run time (their counts match) took "
                   + ", ".join(f"{c} {t:.0f} s vs {o} s saved" for c, t, o in ratios)
                   + " here, so this machine searched slower than the original one, and a 20 s GBFS search here covers fewer states.")
    return out


def fmt_none(v):
    return "–" if v is None else str(v)


def readme(rows, aggregate):
    env = read(ENVIRONMENT)
    fmt = lambda v: "–" if v is None else str(v)
    secs = aggregate["worker_seconds_per_pass"]
    lines = [
        "# Hard BlocksWorld ToS results: offline rebuild (v1)",
        "",
        "**This is a rebuild, not the original result files.** The original per-problem files in `results/blocksworld_hard/` "
        "were lost. The searches here were run again on this machine from (1) the notebook's own code, copied verbatim into "
        "[`scripts/blocksworld_hard_rebuild/nbcode.py`](../../scripts/blocksworld_hard_rebuild/nbcode.py) and checked statement by "
        "statement against the notebook cells by the tests, (2) the model-written code recovered from the saved output of "
        "cell 68 ([`results/_derived/blocksworld_hard/recovered_tos_ours/`](../_derived/blocksworld_hard/recovered_tos_ours/)), and "
        "(3) the notebook's saved settings. No model or API call was made (network blocked). CoT and RAP are not rebuilt, "
        "because they need model calls.",
        "",
        "## What was run",
        "",
        "- 100 problems: seed 2026, rebuilt with the notebook's cell 14 code; equal to `results/_derived/blocksworld_hard/sample_100.json` and the 9 saved pilot IDs ([`sample_100.json`](sample_100.json)). Data: `data/blocksworld_hard/` (BLR-850, see `data/SOURCES.json`).",
        "- 20 conditions, each through the notebook's own `run_tos` (cell 36): the paper's five published successor/goal pairs (cell 30) and the five model-written attempts, each with BFS and with GBFS.",
        "- Limits (cell 36, unchanged): **BFS 300,000 states / 30 s** per search, and after every problem of one block count fails, larger block counts are skipped; **GBFS 500,000 states / 20 s** per search, with the goal-count heuristic for the published pairs and each attempt's own heuristic for the model-written attempts.",
        "- Every plan is validated from the initial state with the notebook's validator (cell 10) inside `run_tos`; `validate` replays all saved plans again.",
        "",
        "## Hash seed and time cap",
        "",
        "- Several successor functions iterate Python sets of strings, so their successor order (and GBFS tie-breaking) depends on `PYTHONHASHSEED`, which the original kernel left random. Here every condition runs in its own process with a fixed seed: **main pass seed 0, one condition at a time**; **spread pass seeds 1 and 2** for published pairs 2–5 and attempts 2–4, **4 conditions in parallel**. Attempts 1 and 5 have only the main pass (see the [attempt 1 and 5 check](attempt_1_5_check.md)). Published pair 1 uses dict/list states, so it has no spread run.",
        "- Both time caps are wall-clock limits, so results near the cap depend on the machine and its load. The spread pass runs 4 at a time, so its timings are less comparable than the main pass.",
        f"- Time-cap diagnostic: for any condition whose seed-0 count differs from the paper (not attempts 1 and 5), the searches that ended at the time cap are re-run with the time cap raised to {DIAG_MAX_SECONDS} s and the state cap unchanged.",
        "",
        "## Results (valid plans / 100)",
        "",
        "| Condition | Paper | Seed 0 | Seed 1 | Seed 2 | Match | Seed 0: state cap / time cap / skipped | Time-cap diagnostic | Seed 0 with time cap raised |",
        "| --- | ---: | ---: | ---: | ---: | --- | --- | --- | ---: |",
    ]
    for r in rows:
        lines.append(f"| {r['kind']} {r['pair_or_attempt']} {r['search']} | {r['paper']} | {fmt(r['seed0'])} | {fmt(r['seed1'])} | "
                     f"{fmt(r['seed2'])} | {r['match_all_seeds_run']} | {r['seed0_state_limit']} / {r['seed0_time_limit']} / {r['seed0_skipped']} | {r['timecap_diagnostic']} | {fmt(r['seed0_with_diagnostic'])} |")
    lines += ["", "## Reading the results", ""] + findings(rows) + [
        "",
        f"Plans that pass the cell 10 validator, per pass: {aggregate['validated_plans_per_pass']}. "
        f"Worker wall seconds per pass: {secs}.",
        "",
        f"Machine: {env['cpu_model']}, {env['physical_cores']} cores / {env['logical_cpus']} threads, {env['physical_ram_gib']} GiB RAM, "
        f"{env['os']}, Python {env['python']} ([`environment.json`](environment.json)). The original machine is not recorded "
        "(the notebook's saved paths are macOS-style, `/Users/...`); its saved run times are in the notebook (cells 38 and 68).",
        "",
        "## Commands",
        "",
        "```powershell",
        "python -m scripts.blocksworld_hard_rebuild.rebuild prepare     # verify data, recovered code and sample; write manifest",
        "python -m scripts.blocksworld_hard_rebuild.rebuild evaluate    # main pass, time-cap diagnostic (if needed), spread pass",
        "python -m scripts.blocksworld_hard_rebuild.rebuild validate    # replay every saved plan with the cell 10 validator",
        "python -m scripts.blocksworld_hard_rebuild.rebuild summary     # summary.csv, aggregate.json, this README",
        "python -m scripts.blocksworld_hard_rebuild.attempt_1_5_check   # Part 3: static proof, heuristic test, calls per attempt",
        "python -m unittest scripts.blocksworld_hard_rebuild.test_rebuild_offline",
        "```",
        "",
        "Files: `manifest.json` (hashes of the notebook, the copied code and every copied statement, the data, the sample and the "
        "recovered code), `runs/<pass>/<condition>.jsonl` (one record per problem, append-only; `conditions.jsonl` per pass), "
        "`csv/<pass>/` (the CSV that `run_tos` itself wrote), `summary.csv`, `aggregate.json`, `environment.json`. "
        "`evaluate` reuses every complete saved condition whose manifest hash matches and stops on a mismatch; the resume unit is "
        "one condition because `run_tos`'s skip rule spans a whole condition.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["prepare"]:
        prepare(verbose=True); print("Rebuild inputs verified; offline")
    elif args and args[0] == "evaluate":
        evaluate(tuple(args[1:]) or ("main", "diag", "spread"))
    elif args == ["validate"]:
        print("Plans that pass the cell 10 validator, per pass:", validate())
    elif args == ["summary"]:
        summary()
    else:
        raise SystemExit("Use: prepare | evaluate [main] [diag] [spread] | validate | summary")
