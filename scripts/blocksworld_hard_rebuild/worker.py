"""One rebuild job in its own process (started by rebuild.py with a fixed PYTHONHASHSEED). Local only, no API.

Reads one JSON job from stdin and writes one JSON result to stdout; progress goes to stderr.
  condition       : one whole condition through the notebook's own run_tos (100 problems, incl. its skip rule)
  diag            : time-cap diagnostic, the notebook's bw_bfs / bw_gbfs on given IDs with max_seconds raised
  heuristic_test  : the notebook's tos_heuristic_test (cell 40) on recovered code, optionally with another goal test
"""
from __future__ import annotations

from . import guard

guard.install()

import contextlib  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
from pathlib import Path  # noqa: E402
import sys  # noqa: E402
from time import perf_counter  # noqa: E402

from . import nbcode as nb  # noqa: E402

PART = {"successor": "succ_code", "goal": "goal_code", "heuristic": "h_code"}


def recovered_code(folder, expected):
    """Recovered code of one attempt, checked against the SHA-256 values in the manifest."""
    g = {}
    for part, key in PART.items():
        text = (Path(folder) / f"{part}.py").read_text(encoding="utf-8")
        if hashlib.sha256(text.encode("utf-8")).hexdigest() != expected[f"{part}.py"]:
            raise RuntimeError(f"Recovered {part}.py in {folder} does not match the manifest")
        g[key] = text
    return g


def install_progress(label):
    """Count searches as run_tos calls them (pass-through wrappers; results are not touched)."""
    state = {"n": 0, "t0": perf_counter()}

    def wrap(fn):
        def counted(*a, **k):
            r = fn(*a, **k)
            state["n"] += 1
            if state["n"] % 10 == 0:
                print(f"    {label}: {state['n']} searches, {perf_counter() - state['t0']:.0f}s", file=sys.stderr, flush=True)
            return r
        return counted
    nb.bw_bfs = wrap(nb.bw_bfs)
    nb.bw_gbfs = wrap(nb.bw_gbfs)


def run_condition(job):
    nb.BW_RESULTS = Path(job["out_dir"])
    install_progress(job["label"])
    if job["kind"] == "paper":
        rows = nb.paper_run(job["algo"], job["variant"])
    else:
        g = recovered_code(job["code_dir"], job["code_sha256"])
        rows = nb.ours_run(job["algo"], g, job["variant"])
    return {"rows": rows}


def run_diag(job):
    if job["kind"] == "paper":
        succ, goal = nb.TOS_VARIANTS[job["variant"]]
        h = nb.h_goal_count
    else:
        _, (succ, goal), h = nb.ours_setup(recovered_code(job["code_dir"], job["code_sha256"]), job["variant"])
    rows = []
    for pid in job["ids"]:
        p = nb.BW_BY_ID[pid]
        limits = {"max_states": nb.TOS_LIMITS[job["algo"]]["max_states"], "max_seconds": job["max_seconds"]}
        r = nb.bw_bfs(p, succ, goal, **limits) if job["algo"] == "bfs" else nb.bw_gbfs(p, succ, goal, h, **limits)
        v = nb.bw_validate_plan(p, r["plan"])
        rows.append({"problem_id": pid, "blocks": nb.BLOCKS[pid], "status": r["status"], "valid": v["valid"],
                     "reason": v["reason"] if r["plan"] is not None else r["status"], "plan_length": v["plan_length"],
                     "plan": json.dumps(r["plan"]), "expanded": r["expanded"], "generated": r["generated"],
                     "search_seconds": round(r["seconds"], 4), "max_seconds": job["max_seconds"]})
        print(f"    {job['label']}: {pid} {r['status']} {r['seconds']:.1f}s", file=sys.stderr, flush=True)
    return {"rows": rows}


def run_heuristic_test(job):
    g = recovered_code(job["code_dir"], job["code_sha256"])
    goal_code = job.get("goal_override") or g["goal_code"]
    h_fn = nb._load_fn(g["h_code"], "heur")
    # The same two lines tos_generate (cell 40) uses before calling tos_heuristic_test:
    variant = nb.bw_make_tos_variant(*nb.tos_load_functions(g["succ_code"], goal_code), nb._str_set, nb.bw_strings_to_atoms, nb._str_set)
    t0 = perf_counter()
    result = nb.tos_heuristic_test(h_fn, variant)
    return {"result": result, "seconds": perf_counter() - t0, "goal_code_used": goal_code}


def main():
    job = json.loads(sys.stdin.read())
    out = {"mode": job["mode"], "pythonhashseed": os.environ.get("PYTHONHASHSEED"),
           "hash_randomization": sys.flags.hash_randomization, "python": sys.version.split()[0]}
    t0 = perf_counter()
    try:
        # run_tos prints its own summary line; send everything printed during the job to stderr so that stdout
        # carries only the JSON result.
        with contextlib.redirect_stdout(sys.stderr):
            out.update({"condition": run_condition, "diag": run_diag, "heuristic_test": run_heuristic_test}[job["mode"]](job))
        out["ok"] = True
    except Exception as exc:  # recorded by the parent as an error; never retried automatically
        out.update(ok=False, error_type=type(exc).__name__, error_message=str(exc)[:1000])
    out["worker_seconds"] = perf_counter() - t0
    sys.stdout.write(json.dumps(out))


if __name__ == "__main__":
    main()
