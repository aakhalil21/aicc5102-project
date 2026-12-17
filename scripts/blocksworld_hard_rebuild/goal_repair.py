"""Goal-test repair for hard BlocksWorld attempts 1 and 5, step 3 and docs (local only, no API, network blocked).

    python -m scripts.blocksworld_hard_rebuild.goal_repair heuristic   # cell 40 heuristic test with the repaired goal test
    python -m scripts.blocksworld_hard_rebuild.goal_repair search      # BFS + GBFS on the 100 problems, PYTHONHASHSEED=0
    python -m scripts.blocksworld_hard_rebuild.goal_repair validate    # replay every saved plan with the cell 10 validator
    python -m scripts.blocksworld_hard_rebuild.goal_repair summary     # summary.csv, README.md

The searches use the rebuild's worker (the notebook's own run_tos, limits, adapters and validator from nbcode.py), one
condition at a time. Each repaired set = recovered successor + repaired goal test + recovered heuristic, read from
results/blocksworld_hard_goal_repair_v1/attempt_0N/ and checked against its result.json hashes.
"""
from __future__ import annotations

from . import guard

guard.install()

from collections import Counter  # noqa: E402
import csv  # noqa: E402
import json  # noqa: E402
from pathlib import Path  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
from time import perf_counter  # noqa: E402

from . import nbcode as nb  # noqa: E402
from . import rebuild as rb  # noqa: E402

ROOT = nb.ROOT
OUT = ROOT / "results/blocksworld_hard_goal_repair_v1"
RUNS = OUT / "runs"
SEED = 0
ATTEMPTS = (1, 5)
REBUILD = ROOT / "results/blocksworld_hard_rebuild_v1"


def code_job(attempt):
    folder = OUT / f"attempt_{attempt:02d}"
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    return {"code_dir": str(folder), "code_sha256": {f"{p}.py": h for p, h in result["sha256"].items()}}


def manifest():
    files = {name: rb.sha_file(rb.HERE / name) for name in ("nbcode.py", "worker.py", "goal_tests.py", "goal_repair.py")}
    return {"seed": SEED, "limits": nb.TOS_LIMITS, "sample": nb.BW_SUBSET, "code": files,
            "attempts": {k: code_job(k)["code_sha256"] for k in ATTEMPTS}}


def manifest_hash():
    return rb.sha_bytes(rb.canonical(manifest()))


def heuristic():
    out = {}
    for k in ATTEMPTS:
        job = {"mode": "heuristic_test", "label": f"ours{k:02d} heuristic", **code_job(k)}
        r = rb.run_worker(job, SEED)
        if not r.get("ok"):
            raise RuntimeError(f"heuristic test for attempt {k} failed to run: {r.get('error_type')}: {r.get('error_message')}")
        out[f"attempt_{k:02d}"] = {"ok": r["result"]["ok"], "example": r["result"]["example"], "seconds": round(r["seconds"], 2),
                                   "goal_code_used": r["goal_code_used"], "pythonhashseed": r["pythonhashseed"]}
        print(f"attempt {k}: heuristic test {'pass' if r['result']['ok'] else 'FAIL'} ({r['seconds']:.1f}s) {r['result']['example'] or ''}")
    (OUT / "heuristic_test.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


def search():
    mh = manifest_hash()
    (OUT / "manifest.json").write_text(json.dumps({**manifest(), "manifest_sha256": mh}, indent=1) + "\n", encoding="utf-8")
    t_all = perf_counter()
    for k in ATTEMPTS:
        for algo in ("bfs", "gbfs"):
            name = f"ours{k:02d}_{algo}"
            path = RUNS / f"{name}.jsonl"
            if rb.saved_condition(path, mh, 100) is not None:
                print(f"{name}: saved, reused")
                continue
            t = perf_counter()
            with tempfile.TemporaryDirectory(prefix="bw_goal_repair_") as tmp:
                job = {"mode": "condition", "kind": "ours", "variant": k, "algo": algo, "label": f"{name} seed {SEED}",
                       "out_dir": tmp, **code_job(k)}
                r = rb.run_worker(job, SEED)
                if not r.get("ok"):
                    raise RuntimeError(f"{name} failed: {r.get('error_type')}: {r.get('error_message')}")
                records = [{"pass": "goal_repair_seed0", "seed": SEED, "condition": name, "kind": "ours", "variant": k, "algo": algo,
                            "manifest_sha256": mh, "outcome": rb.outcome(row), **row} for row in r["rows"]]
                if len(records) != 100:
                    raise RuntimeError(f"{name}: run_tos returned {len(records)} rows")
                rb.append(path, records)
                (OUT / "csv").mkdir(parents=True, exist_ok=True)
                for f in Path(tmp).glob("*.csv"):
                    shutil.copyfile(f, OUT / "csv" / f.name)
            rb.append(RUNS / "conditions.jsonl", [{"condition": name, "seed": SEED, "manifest_sha256": mh,
                                                   "valid": sum(x["valid"] for x in records),
                                                   "outcomes": dict(Counter(x["outcome"] for x in records)),
                                                   "worker_seconds": r["worker_seconds"], "worker_wall_seconds": r["worker_wall_seconds"],
                                                   "pythonhashseed": r["pythonhashseed"]}])
            print(f"{name}: valid {sum(x['valid'] for x in records)}/100 in {perf_counter() - t:.0f}s "
                  f"| total {perf_counter() - t_all:.0f}s", flush=True)


def records(path):
    return rb.prior(path)


def validate():
    counts = {}
    for path in sorted(RUNS.glob("ours*.jsonl")):
        n = 0
        for r in records(path):
            v = nb.bw_validate_plan(nb.BW_BY_ID[r["problem_id"]], json.loads(r["plan"]))
            if v["valid"] != r["valid"]:
                raise RuntimeError(f"Validator disagrees with the saved record: {path.stem} {r['problem_id']}")
            n += v["valid"]
        counts[path.stem] = n
    print("Plans that pass the cell 10 validator:", counts)
    return counts


def _valid(path):
    return sum(r["valid"] for r in records(path))


def summary():
    validated = validate()
    tests = json.loads((OUT / "goal_tests_recovered.json").read_text(encoding="utf-8"))["attempts"]
    heur = json.loads((OUT / "heuristic_test.json").read_text(encoding="utf-8"))
    before_h = json.loads((REBUILD / "attempt_1_5_check.json").read_text(encoding="utf-8"))
    calls_before = before_h["model_calls"]["per_attempt"]
    rows = []
    for k in ATTEMPTS:
        a = f"attempt_{k:02d}"
        res = json.loads((OUT / a / "result.json").read_text(encoding="utf-8"))
        h_before = before_h["heuristic_unit_test"][a]["a_as_generated"]
        rows.append({"attempt": k, "stage": "before (original generation, rebuild seed 0)",
                     "goal_code": " ".join(l.strip() for l in tests[a]["goal_code"].strip().splitlines()[1:]),
                     "goal_tests_pass": tests[a]["ok"], "heuristic_test_pass": h_before["ok"],
                     "bfs_solved": _valid(REBUILD / f"runs/main_seed0/ours{k:02d}_bfs.jsonl"),
                     "gbfs_solved": _valid(REBUILD / f"runs/main_seed0/ours{k:02d}_gbfs.jsonl"),
                     "model_calls": calls_before[a]["model_calls"], "model_calls_total": calls_before[a]["model_calls"],
                     "input_tokens": "not saved", "output_tokens": "not saved", "reasoning_tokens": "not saved"})
        goal_after = (OUT / a / "goal.py").read_text(encoding="utf-8")
        rows.append({"attempt": k, "stage": "after (goal-test repair, seed 0)",
                     "goal_code": " ".join(l.strip() for l in goal_after.strip().splitlines()[1:]),
                     "goal_tests_pass": res["goal_tests_pass"], "heuristic_test_pass": heur[a]["ok"],
                     "bfs_solved": validated[f"ours{k:02d}_bfs"], "gbfs_solved": validated[f"ours{k:02d}_gbfs"],
                     "model_calls": res["calls"], "model_calls_total": calls_before[a]["model_calls"] + res["calls"],
                     "input_tokens": res["input_tokens"], "output_tokens": res["output_tokens"], "reasoning_tokens": res["reasoning_tokens"]})
    with (OUT / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (OUT / "README.md").write_text(readme(rows, validated, heur), encoding="utf-8")
    for r in rows:
        print({k: v for k, v in r.items() if k != "goal_code"})
    return rows


def readme(rows, validated, heur):
    log = [json.loads(l) for l in (OUT / "calls_log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    responses = [e for e in log if e["event"] == "response"]
    n_req = sum(e["event"] == "request" for e in log)
    tok = lambda key: sum(((e.get("usage") or {}).get(key) or 0) for e in responses)
    reasoning = sum((((e.get("usage") or {}).get("completion_tokens_details") or {}).get("reasoning_tokens") or 0) for e in responses)
    cond = {r["condition"]: r for r in records(RUNS / "conditions.jsonl")}
    others = {k: (_valid(REBUILD / f"runs/main_seed0/ours{k:02d}_bfs.jsonl"), _valid(REBUILD / f"runs/main_seed0/ours{k:02d}_gbfs.jsonl"))
              for k in (2, 3, 4)}
    fmt = lambda v: "yes" if v is True else "no" if v is False else str(v)
    lines = [
        "# Hard BlocksWorld: goal-test repair for model-written attempts 1 and 5 (v1)",
        "",
        "**Extension / adapted run.** A goal unit test was added to code generation. The original pipeline (notebook 04, "
        "cell 40, `tos_generate`) unit-tests the successor function and the heuristic but never the goal test. This is not "
        "part of the ToS paper's protocol.",
        "",
        "**The original attempts 1 and 5 scored 0/100 with BFS and with GBFS.** Those results stay as they are; see the "
        "offline rebuild in [`../blocksworld_hard_rebuild_v1/`](../blocksworld_hard_rebuild_v1/) (and its "
        "[attempt 1 and 5 check](../blocksworld_hard_rebuild_v1/attempt_1_5_check.md)). Their goal test was "
        "`return state == goal_state`, which can never be true because a full state always has more facts than the "
        "goal's `on` facts.",
        "",
        "## What changed",
        "",
        "- **Only the goal test.** For each attempt, `successor.py` and `heuristic.py` are byte copies of the recovered code "
        "(`results/_derived/blocksworld_hard/recovered_tos_ours/`); only `goal.py` is new.",
        "- **Goal unit tests** ([`goal_tests_recovered.md`](goal_tests_recovered.md), "
        "`scripts/blocksworld_hard_rebuild/goal_tests.py`): a subset check, the notebook's own `goal_subset`. Accept 20 "
        "final states of validated plans (must be True), reject the 20 states one action earlier (must be False), and agree "
        "with the subset check on all 100 initial states. The cases use the rebuild's attempt 2 GBFS plans on the same 100 "
        "problems. On the recovered code, attempts 2-4 pass and attempts 1 and 5 fail (0/20 accepted).",
        "- **Feedback** (`scripts/blocksworld_hard_rebuild/goal_repair_generate.py`): a new conversation per attempt. "
        "Message 1 = the state-format sentence of cell 40's successor prompt (up to the example) + cell 40's goal prompt. "
        "Message 2 = the attempt's recovered goal code as the assistant turn (the original answer text was not saved). "
        "Message 3 = `FEEDBACK: <first failing test> Please rewrite the goal test function. Provide only the python code.`, "
        "the notebook's feedback style. At most 2 rounds per attempt; code extracted with cell 40's `tos_extract_python`.",
        f"- **Model:** deployment `gpt-6-luna-2` from `.env` (the same as the original runs), answers from "
        f"`{responses[0]['model'] if responses else '-'}`, `max_completion_tokens` 16384, nothing else sent (cell 20 and 22 "
        "settings), no retries.",
        f"- **Cost:** {n_req} requests (limit 10): {tok('prompt_tokens')} input, {tok('completion_tokens')} output "
        f"({reasoning} of them reasoning) tokens in total. Every request and response is in [`calls_log.jsonl`](calls_log.jsonl).",
        "",
        "## Results (100 problems, seed 2026 sample, PYTHONHASHSEED=0)",
        "",
        "| Attempt | Stage | Goal test | Goal tests | Heuristic test (cell 40) | BFS solved | GBFS solved | Model calls (total) | Tokens in / out / reasoning |",
        "| --- | --- | --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for r in rows:
        lines.append(f"| {r['attempt']} | {r['stage']} | `{r['goal_code']}` | {'pass' if r['goal_tests_pass'] else 'fail'} | "
                     f"{'pass' if r['heuristic_test_pass'] else 'fail'} | {r['bfs_solved']}/100 | {r['gbfs_solved']}/100 | "
                     f"{r['model_calls']} ({r['model_calls_total']}) | {r['input_tokens']} / {r['output_tokens']} / {r['reasoning_tokens']} |")
    lines += [
        "",
        "For comparison, attempts 2-4 (correct goal test from the start), rebuild seed 0: "
        + "; ".join(f"attempt {k} BFS {b}/100, GBFS {g}/100" for k, (b, g) in others.items()) + ".",
        "",
        "Heuristic test with the repaired goal test and the unchanged heuristic: "
        + "; ".join(f"attempt {a[-1]} {'pass' if v['ok'] else 'fail'}" for a, v in heur.items())
        + ". With the original goal test the same heuristics failed it (rebuild check: `greedy best-first search with your "
          "heuristic did not solve 10 of 10 small test problems within 5 seconds`). "
        + ("So the failure of these final heuristics came from the goal-test bug, not from the heuristics. "
           if all(v["ok"] for v in heur.values()) else "")
        + "Only the final heuristic of each attempt is known; the two earlier ones (before the two heuristic feedback "
          "rounds) were never printed, so whether they were also fine cannot be tested.",
        "",
        "Limits (cell 36, unchanged): BFS 300,000 states / 30 s per search, skipping larger sizes after a whole size fails; "
        "GBFS 500,000 states / 20 s with the attempt's own heuristic. One search at a time. Every plan is validated from the "
        f"initial state (cell 10) inside `run_tos` and again by `validate`: {validated}. Worker seconds: "
        + ", ".join(f"{c} {v['worker_seconds']:.0f} s" for c, v in cond.items()) + ".",
        "",
        "## Files",
        "",
        "- `attempt_0N/`: `successor.py`, `heuristic.py` (unchanged), `goal.py` (repaired), `conversation.json` (messages and "
        "goal-test history), `usage.csv` (per call), `result.json` (hashes, calls, tokens).",
        "- `calls_log.jsonl` (append-only request/response log), `goal_tests_recovered.{md,json}`, `heuristic_test.json`, "
        "`runs/*.jsonl` (one record per problem), `csv/` (the CSVs `run_tos` wrote), `manifest.json`, `summary.csv`.",
        "",
        "## Commands",
        "",
        "```powershell",
        "python -m scripts.blocksworld_hard_rebuild.goal_tests                     # step 1, no API",
        "python -m scripts.blocksworld_hard_rebuild.goal_repair_generate --dry-run # print the first request, no API",
        "python -m scripts.blocksworld_hard_rebuild.goal_repair_generate           # step 2, PAID (skips attempts already done)",
        "python -m scripts.blocksworld_hard_rebuild.goal_repair heuristic          # step 3, no API",
        "python -m scripts.blocksworld_hard_rebuild.goal_repair search",
        "python -m scripts.blocksworld_hard_rebuild.goal_repair summary",
        "python -m unittest scripts.blocksworld_hard_rebuild.test_goal_repair_offline",
        "```",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    cmd = sys.argv[1:]
    if cmd == ["heuristic"]:
        heuristic()
    elif cmd == ["search"]:
        search()
    elif cmd == ["validate"]:
        validate()
    elif cmd == ["summary"]:
        summary()
    else:
        raise SystemExit("Use: heuristic | search | validate | summary")
