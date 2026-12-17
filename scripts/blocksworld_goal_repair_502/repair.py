"""502-set goal-test repair for fresh ToS attempt 2: the free steps (local only, no API, network blocked).

    python -m scripts.blocksworld_goal_repair_502.repair harness      # step 1: attempts 1-3 as saved vs the saved CSVs
    python -m scripts.blocksworld_goal_repair_502.repair goal-tests   # step 2: goal unit tests on attempts 1-3
    python -m scripts.blocksworld_goal_repair_502.repair search       # step 4: attempt 2 with the repaired goal test
    python -m scripts.blocksworld_goal_repair_502.repair summary      # summary.csv and README.md

Every search runs in its own process (worker.py) with PYTHONHASHSEED=0, one at a time, through notebook 03's own
run_variant (cell 43: bw_bfs with 500,000 states / 60 s, then bw_validate_plan). The paid step is generate.py.
"""
from __future__ import annotations

from scripts.blocksworld_hard_rebuild import guard

guard.install()

from collections import Counter  # noqa: E402
import csv  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
from pathlib import Path  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from time import perf_counter  # noqa: E402

from . import goal_tests as gt  # noqa: E402
from . import nbcode03 as nb  # noqa: E402

ROOT = nb.ROOT
OUT = ROOT / "results/blocksworld_goal_repair_502_v1"
RUNS = OUT / "runs"
SAVED = ROOT / "results/blocksworld"
SEED = 0


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_worker(job):
    env = {**os.environ, "PYTHONHASHSEED": str(SEED)}
    t0 = perf_counter()
    proc = subprocess.run([sys.executable, "-m", "scripts.blocksworld_goal_repair_502.worker"], cwd=ROOT, env=env,
                          input=json.dumps(job).encode(), stdout=subprocess.PIPE, stderr=None)
    out = json.loads(proc.stdout)
    out["worker_wall_seconds"] = perf_counter() - t0
    if not out.get("ok"):
        raise RuntimeError(f"worker failed: {out.get('error_type')}: {out.get('error_message')}")
    if out["pythonhashseed"] != str(SEED):
        raise RuntimeError("worker did not get PYTHONHASHSEED=0")
    return out


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise RuntimeError(f"{path} already exists; delete it by hand to run again")
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def run_search(name, successor, goal, csv_dir):
    path = RUNS / f"{name}.jsonl"
    if path.exists():
        print(f"{name}: saved, reused ({path.name})")
        return read_jsonl(path)
    csv_dir.mkdir(parents=True, exist_ok=True)
    out = run_worker({"mode": "run", "name": name.replace("harness_", ""), "successor": str(successor), "goal": str(goal),
                      "out_dir": str(csv_dir)})
    meta = {"seed": SEED, "successor_sha256": sha_file(successor), "goal_sha256": sha_file(goal),
            "nbcode03_sha256": sha_file(Path(nb.__file__)), "worker_seconds": round(out["worker_seconds"], 3)}
    rows = [{**r, **meta} for r in out["rows"]]
    if len(rows) != 502:
        raise RuntimeError(f"{name}: run_variant returned {len(rows)} rows")
    write_jsonl(path, rows)
    print(f"{name}: valid {sum(r['valid'] for r in rows)}/502 in {out['worker_wall_seconds']:.1f}s", flush=True)
    return rows


def saved_csv(name):
    return {r["problem_id"]: r for r in csv.DictReader((SAVED / f"tos_{name}_all502.csv").open(encoding="utf-8"))}


def compare_with_saved(rows, name):
    saved = saved_csv(name)
    same_status = sum(saved[r["problem_id"]]["status"] == r["status"] for r in rows)
    same_valid = sum((saved[r["problem_id"]]["valid"] == "True") == bool(r["valid"]) for r in rows)
    same_plan = sum(json.loads(saved[r["problem_id"]]["plan"]) == json.loads(r["plan"]) for r in rows)
    return {"saved_valid": sum(v["valid"] == "True" for v in saved.values()), "rebuilt_valid": sum(bool(r["valid"]) for r in rows),
            "same_status": same_status, "same_valid": same_valid, "same_plan": same_plan, "problems": len(rows)}


def harness():
    report = {}
    for k in (1, 2, 3):
        folder = SAVED / "fresh_tos" / f"attempt_{k:02d}"
        rows = run_search(f"harness_fresh{k:02d}", folder / "successor_final.py", folder / "goal_final.py", OUT / "csv/harness")
        report[f"fresh{k:02d}"] = {**compare_with_saved(rows, f"fresh{k:02d}"),
                                   "statuses": dict(Counter(r["status"] for r in rows))}
        print(f"  fresh{k:02d}: {report[f'fresh{k:02d}']}")
    ok = all(v["saved_valid"] == v["rebuilt_valid"] and v["same_status"] == v["same_valid"] == 502 for v in report.values())
    report["matches_saved"] = ok
    (OUT / "harness_check.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print("Harness matches the saved CSVs:", ok)
    if not ok:
        raise SystemExit("Harness check failed: stop before any paid call")
    return report


def goal_tests_saved():
    cases = gt.build_cases()
    out = {"rule": "subset check: every goal fact holds in the state (cell 37 goal_subset)",
           "plans_from": "runs/harness_fresh01.jsonl", "accept_reject_problems": [pid for pid, _, _ in cases["accept"]],
           "initial_states_where_goal_already_holds": [pid for pid, _, w in cases["initial"] if w], "attempts": {}}
    for k in (1, 2, 3):
        code = gt.saved_goal(k)
        r = run_worker({"mode": "goal_tests", "goal_code": code})["result"]
        out["attempts"][f"attempt_{k:02d}"] = {"goal_code": code, **r}
        g = r["groups"]
        print(f"attempt {k}: {'pass' if r['ok'] else 'FAIL'} | accept {g['accept']['passed']}/{g['accept']['cases']} "
              f"reject {g['reject']['passed']}/{g['reject']['cases']} initial {g['initial']['passed']}/{g['initial']['cases']}")
        if not r["ok"]:
            print("   ", r["first_failure"])
    (OUT / "goal_tests_saved.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


def oracle_lengths():
    return {pid: int(r["plan_length"]) for pid, r in saved_csv("oracle_reference").items() if r["valid"] == "True"}


def counts(rows):
    opt = oracle_lengths()
    return {"solved": sum(r["status"] == "GOAL_FOUND" for r in rows), "valid": sum(bool(r["valid"]) for r in rows),
            "shortest": sum(bool(r["valid"]) and r["plan_length"] == opt[r["problem_id"]] for r in rows),
            "statuses": dict(Counter(r["status"] for r in rows))}


def search():
    folder = OUT / "attempt_02"
    if not (folder / "result.json").exists():
        raise SystemExit("Run generate.py first (step 3)")
    res = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    if not res["goal_tests_pass"]:
        raise SystemExit("The repaired goal test does not pass the goal tests; not searching")
    rows = run_search("fresh02_goal_repaired", folder / "successor_final.py", folder / "goal.py", OUT / "csv")
    # replay every plan from the initial state with the cell 19 validator, independently of run_variant
    for r in rows:
        v = nb.bw_validate_plan(nb.BW_BY_ID[r["problem_id"]], json.loads(r["plan"]))
        if v["valid"] != r["valid"]:
            raise RuntimeError(f"validator disagrees with the saved record for {r['problem_id']}")
    c = counts(rows)
    (OUT / "search_counts.json").write_text(json.dumps(c, indent=1) + "\n", encoding="utf-8")
    print("fresh02 with repaired goal test:", c)
    return c


def _goal_body(code):
    return " ".join(l.strip() for l in code.strip().splitlines()[1:])


def summary():
    harness_rows = {k: read_jsonl(RUNS / f"harness_fresh{k:02d}.jsonl") for k in (1, 2, 3)}
    after_rows = read_jsonl(RUNS / "fresh02_goal_repaired.jsonl")
    tests = json.loads((OUT / "goal_tests_saved.json").read_text(encoding="utf-8"))["attempts"]
    res = json.loads((OUT / "attempt_02/result.json").read_text(encoding="utf-8"))
    costs = {int(r["attempt"]): r for r in csv.DictReader((SAVED / "tos_fresh_codegen_costs.csv").open(encoding="utf-8"))}
    before, after = counts(harness_rows[2]), counts(after_rows)
    goal_after = (OUT / "attempt_02/goal.py").read_text(encoding="utf-8")
    c2 = costs[2]
    rows = [
        {"attempt": 2, "stage": "before (original generation; Step 1 re-run = saved CSV)", "goal_code": _goal_body(tests["attempt_02"]["goal_code"]),
         "goal_tests_pass": tests["attempt_02"]["ok"], "bfs_solved": before["solved"], "valid": before["valid"],
         "shortest": before["shortest"], "model_calls": int(c2["llm_calls"]), "model_calls_total": int(c2["llm_calls"]),
         "input_tokens": int(c2["input_tokens"]), "output_tokens": int(c2["output_tokens"]), "reasoning_tokens": int(c2["reasoning_tokens"])},
        {"attempt": 2, "stage": "after (goal-test repair)", "goal_code": _goal_body(goal_after),
         "goal_tests_pass": res["goal_tests_pass"], "bfs_solved": after["solved"], "valid": after["valid"],
         "shortest": after["shortest"], "model_calls": res["calls"], "model_calls_total": int(c2["llm_calls"]) + res["calls"],
         "input_tokens": res["input_tokens"], "output_tokens": res["output_tokens"], "reasoning_tokens": res["reasoning_tokens"]},
    ]
    with (OUT / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    others = {k: counts(harness_rows[k]) for k in (1, 3)}
    (OUT / "README.md").write_text(readme(rows, others, res, after), encoding="utf-8", newline="\n")
    for r in rows:
        print({k: v for k, v in r.items() if k != "goal_code"})


def readme(rows, others, res, after):
    log = read_jsonl(OUT / "calls_log.jsonl")
    n_req = sum(e["event"] == "request" for e in log)
    resp = [e for e in log if e["event"] == "response"]
    secs = sum(e["seconds"] for e in resp)
    t = rows[1]
    lines = [
        "# BlocksWorld 502: goal-test repair for fresh ToS attempt 2 (v1)",
        "",
        "**This is a post-hoc repair (adapted run).** We added a goal unit test to code generation. The original pipeline "
        "(notebook 03, cell 52, `tos_generate`) tests only the successor function. It never tests the goal test.",
        "",
        "**The original attempt 2 scored 0/502.** That result stays as it is: `results/blocksworld/tos_fresh02_all502.csv` "
        "and `results/blocksworld/fresh_tos/attempt_02/`. Its goal test was `return state == goal_state`. A full state always "
        "has more facts than the goal's `on` facts, so the test is never true. BFS then searched the whole state space "
        "and stopped with `SEARCH_EXHAUSTED` on every problem.",
        "",
        "## What changed",
        "",
        "- Only the goal test. `attempt_02/successor_final.py` is a byte copy of the saved successor.",
        "- Goal unit tests (`scripts/blocksworld_goal_repair_502/goal_tests.py`): accept 26 final states of validated plans, "
        "reject the state one action earlier, and agree with the subset check on all 502 initial states. Attempts 1 and 3 "
        "pass. Attempt 2 fails. The unit-test states come from the same 502 problems that are evaluated (accept: final "
        "states of fresh attempt 1's validated plans; reject: the state one action earlier; plus all 502 initial states), "
        "so this repair is a diagnostic, not a held-out evaluation.",
        "- Feedback (`scripts/blocksworld_goal_repair_502/generate.py`): we continued attempt 2's saved conversation. The 4 "
        "saved messages are unchanged. We added one message in notebook 03's feedback style: `FEEDBACK: <failing test> Please "
        "rewrite the goal test function. Provide only the python code.` The answer was parsed with cell 52's "
        "`tos_extract_python`.",
        f"- Model: deployment `gpt-6-luna-2` from `.env`, as in notebook 03. Answers came from "
        f"`{resp[0]['model'] if resp else '-'}`. Only `max_completion_tokens` 16384 was sent. No retries.",
        f"- Cost: {n_req} call(s) (limit 2), {t['input_tokens']} input and {t['output_tokens']} output tokens "
        f"({t['reasoning_tokens']} reasoning), {secs:.1f} s. Every request and response is in `calls_log.jsonl` "
        "(no key, endpoint or headers).",
        "",
        "## Results (502 problems, notebook 03 BFS: 500,000 states / 60 s, PYTHONHASHSEED=0)",
        "",
        "| Stage | Goal test | Goal tests | BFS solved | Valid | Shortest | Model calls (total) | Tokens in / out / reasoning |",
        "| --- | --- | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for r in rows:
        lines.append(f"| {r['stage']} | `{r['goal_code']}` | {'pass' if r['goal_tests_pass'] else 'fail'} | {r['bfs_solved']}/502 | "
                     f"{r['valid']}/502 | {r['shortest']}/502 | {r['model_calls']} ({r['model_calls_total']}) | "
                     f"{r['input_tokens']} / {r['output_tokens']} / {r['reasoning_tokens']} |")
    lines += [
        "",
        "Shortest = the plan has the same length as the oracle BFS plan in `results/blocksworld/tos_oracle_reference_all502.csv` "
        "(the reference notebook 03 uses in cell 50). Every plan was checked from the initial state with cell 19's validator, "
        "inside `run_variant` and again after the run.",
        "",
        "For comparison, fresh attempts 1 and 3 (correct goal test from the start), re-run in Step 1: "
        + "; ".join(f"attempt {k}: {c['valid']}/502 valid, {c['shortest']}/502 shortest" for k, c in others.items()) + ".",
        "",
        "Step 1 re-ran attempts 1-3 as saved and matched the saved CSVs (`harness_check.json`). "
        f"Search statuses after the repair: {after['statuses']}.",
        "",
        "## Files",
        "",
        "- `attempt_02/`: `conversation.json` (the 4 saved messages plus the new ones, and the goal-test history), "
        "`goal.py` (repaired), `successor_final.py` (unchanged byte copy), `usage.csv`, `result.json`.",
        "- `calls_log.jsonl`, `harness_check.json`, `goal_tests_saved.json`, `search_counts.json`, `summary.csv`, "
        "`runs/*.jsonl` (one record per problem), `csv/` (the CSVs `run_variant` wrote).",
        "",
        "## Commands",
        "",
        "```powershell",
        "python -m scripts.blocksworld_goal_repair_502.repair harness",
        "python -m scripts.blocksworld_goal_repair_502.repair goal-tests",
        "python -m scripts.blocksworld_goal_repair_502.generate --dry-run   # print the request, no call",
        "python -m scripts.blocksworld_goal_repair_502.generate             # PAID, at most 2 calls; skips if done",
        "python -m scripts.blocksworld_goal_repair_502.repair search",
        "python -m scripts.blocksworld_goal_repair_502.repair summary",
        "python -m unittest scripts.blocksworld_goal_repair_502.test_repair_offline",
        "```",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    cmd = sys.argv[1:]
    actions = {"harness": harness, "goal-tests": goal_tests_saved, "search": search, "summary": summary}
    if len(cmd) != 1 or cmd[0] not in actions:
        raise SystemExit("Use: harness | goal-tests | search | summary")
    actions[cmd[0]]()
