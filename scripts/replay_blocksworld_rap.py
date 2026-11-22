"""Replay Haleema's RAP runs offline from the saved response cache (no API calls).

Why: RAP run 2 (results/blocksworld/rap_s1/) was stopped by a KeyboardInterrupt, so no
per-problem CSV was written. The saved cache files do not say which problem they belong to.
RAP's search is deterministic once the model replies are fixed, so we can re-run the
notebook's own RAP code with a call function that ONLY reads the cache:
  - every reply found in the cache  -> the problem finished in the original run
  - any reply missing               -> the problem did not finish (or a call failed)

We first replay RAP run 1 (rap_s0) and compare with rap_s0_results.csv. Only if run 1 is
reproduced exactly do we trust the run 2 replay.

The notebook code is executed from the notebook file itself (definition cells only; the
cell that builds the Azure client is NOT executed). Nothing under results/blocksworld/ is
changed. Output goes to results/_derived/blocksworld/.

Usage: python scripts/replay_blocksworld_rap.py [--suffix _2026-11-21]

2026-11-21: with --suffix every output gets that suffix. Without it, the script refuses to change
an existing output file, so the 325-problem files quoted in the paper are never overwritten (for
example after copying in the newer rap_s1/ cache files from Haleema's laptop).
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 2026-11-21: the repaired v5 moved to archive/. It holds the code that produced rap_s0 and the first
# part of rap_s1 (the v6 RAP prompts are the same; v6 only changed the runner/checkpointing).
NOTEBOOK = ROOT / "archive" / "blocksworld_v5_repaired" / "03_haleema_blocksworld_completed_v5.ipynb"
BW = ROOT / "results" / "blocksworld"
OUT = ROOT / "results" / "_derived" / "blocksworld"

# Cells that only define data/helpers, found in this order by their first line
# (so inserted note cells do not matter, and a changed cell fails loudly).
DEFINITION_CELLS = [
    "from pathlib import Path",                                      # setup: ROOT, DATA
    "blocksworld_domain = ",                                         # load domain/problems
    "from pathlib import Path",                                      # paths, BW_RESULTS
    "def bw_parse_problem(path):",
    "def bw_apply(state, action):",
    "import random, hashlib",                                        # BW_SUBSET, BW_BY_ID
    "# ---- Switches, multi-turn cached call helper and usage meter",
    "# ---- Prompt parts and small helpers shared by CoT, RAP and the offline mock",
    "~# RAP (Hao et al., EMNLP 2023)",                               # "~" = phrase near the top
]
# Settings used for the real runs (results/blocksworld/run_settings.jsonl).
DEPLOYMENT = "gpt-6-luna-2"
MAX_COMPLETION_TOKENS = 16384


class CacheMiss(Exception):
    pass


def load_namespace():
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    ns = {"__name__": "bw_replay"}
    # Values that the skipped client cell (24) would have defined. No key, no client.
    ns["config"] = {"AZURE_OPENAI_DEPLOYMENT": DEPLOYMENT}
    ns["LLM_SETTINGS"] = {"max_completion_tokens": MAX_COMPLETION_TOKENS, "timeout": 240, "retries": 0}
    import os
    # Safety net: results/ is read-only while we run notebook code (results/_derived/ stays writable).
    sys.path.append(str(ROOT / "scripts"))
    import offline_mode
    offline_mode._STATE.update(ns={"RUN_PAID": False, "RERUN_LOCAL": False},
                               results=(ROOT / "results").resolve(),
                               derived=(ROOT / "results" / "_derived").resolve())
    offline_mode._install()
    cwd = os.getcwd()
    os.chdir(ROOT / "notebooks")  # the setup cell finds the repo from notebooks/
    try:
        sources = []
        for c in nb["cells"]:
            s = "".join(c["source"]) if c["cell_type"] == "code" else ""
            if s.startswith("%%"):              # skip a %%paid / %%rerun first line if present
                s = s.split("\n", 1)[1]
            sources.append(s)
        pos = 0
        for start in DEFINITION_CELLS:
            idx = next((i for i in range(pos, len(sources))
                        if (start[1:] in sources[i][:400] if start.startswith("~")
                            else sources[i].lstrip().startswith(start))), None)
            if idx is None:
                raise RuntimeError(f"Could not find the notebook cell starting with {start!r}")
            pos = idx + 1
            src = sources[idx]
            # Cell 21 also rewrites results/blocksworld/shared_subset.json; we only need its variables.
            src = src.replace('(BW_RESULTS / "shared_subset.json").write_text(json.dumps(\n'
                              '    {"seed": SUBSET_SEED, "size": SUBSET_SIZE, "note": "whole dataset", '
                              '"ids": BW_SUBSET, "pilot_ids": BW_PILOT}, indent=2))\n', "")
            lines = [l for l in src.splitlines() if not l.lstrip().startswith(("%", "!"))]
            exec(compile("\n".join(lines), f"<notebook cell {idx}>", "exec"), ns)
    finally:
        os.chdir(cwd)
    # retries = 0: a cache miss is final (no sleeping, no retry). Retries never changed the result
    # of a successful call, and only one meter call is counted either way.
    ns["LLM_SETTINGS"]["retries"] = 0
    # LLMMeter.call sleeps 2 s after a failed call (rate-limit back-off). A cache miss is not a
    # rate limit, so skip the wait. This only removes the delay; results are the same.
    import types as _types
    ns["time"] = _types.SimpleNamespace(sleep=lambda s: None, perf_counter=ns["time"].perf_counter,
                                        time=ns["time"].time)
    return ns


def make_cache_only_call(ns, misses, trace):
    def call_llm(prompt_or_messages, tag, sample=0):
        msgs = ([{"role": "user", "content": prompt_or_messages}]
                if isinstance(prompt_or_messages, str) else prompt_or_messages)
        extra = {k: ns["LLM_SETTINGS"][k] for k in ns["_DECODING_KEYS"] if ns["LLM_SETTINGS"].get(k) is not None}
        request = {"deployment": DEPLOYMENT, "messages": msgs,
                   "max_completion_tokens": MAX_COMPLETION_TOKENS, "sample": sample, **extra}
        key = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        path = BW / tag / f"{key}.json"
        if path.exists():
            trace.append("hit")
            return json.loads(path.read_text())
        trace.append("miss")
        misses.append(key)
        # Same shape as a failed call in the notebook (errors were never cached).
        return {"error": "CacheMiss", "text": "", "usage": None, "seconds": 0.0}
    return call_llm


def classify(trace):
    """complete: every reply cached. failed_call_then_continued: a reply is missing but later
    replies of the same problem ARE cached, so the original search went on (a failed API call;
    failed calls were never cached). not_finished: from the first missing reply on, nothing is
    cached (the run stopped inside this problem, or never reached it)."""
    if "miss" not in trace:
        return "complete"
    if "hit" not in trace:
        return "not_started"
    last_hit = max(i for i, t in enumerate(trace) if t == "hit")
    first_miss = trace.index("miss")
    if first_miss > last_hit:
        return "not_finished"
    # every miss before the last hit was followed by more cached replies
    trailing = trace[last_hit + 1:]
    return "failed_call_then_continued" if not trailing else "not_finished"


def replay(ns, tag, sample):
    rows = []
    for pid in ns["BW_SUBSET"]:
        misses, trace = [], []
        ns["call_llm"] = make_cache_only_call(ns, misses, trace)
        p = ns["BW_BY_ID"][pid]
        r = ns["rap_solve"](p, None, tag, sample)
        v = ns["bw_validate_plan"](p, r["plan"])
        m = r["meter"].as_dict()
        rows.append({"problem_id": pid, "status": classify(trace), "cache_misses": len(misses), "valid": v["valid"],
                     "plan": json.dumps(r["plan"]), "plan_length": v["plan_length"],
                     "llm_calls": m["llm_calls"], "input_tokens": m["input_tokens"],
                     "output_tokens": m["output_tokens"]})
    return rows


def _write_new(path, text):
    """Write a derived file, but never change an existing one (use --suffix for a new version)."""
    if path.exists():
        old = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
        if old != text.replace("\r\n", "\n"):
            raise SystemExit(f"{path.relative_to(ROOT)} exists with different content. Re-run with "
                             "--suffix _YYYY-MM-DD to write a new version next to it.")
        print(f"{path.name}: unchanged (same content), not rewritten")
        return
    path.write_bytes(text.encode("utf-8"))


def main():
    import argparse
    import io
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="", help="added to every output file name, e.g. _2026-11-21")
    sfx = ap.parse_args().suffix
    ns = load_namespace()
    OUT.mkdir(parents=True, exist_ok=True)

    # 1) Check the method on run 1.
    run1 = replay(ns, "rap_s0", 0)
    with (BW / "rap_s0_results.csv").open(newline="", encoding="utf-8") as f:
        saved = {r["problem_id"]: r for r in csv.DictReader(f)}
    # A cache miss in run 1 must be exactly one of the failed calls the CSV recorded (llm_errors).
    mism = [r["problem_id"] for r in run1
            if str(r["cache_misses"]) != saved[r["problem_id"]]["llm_errors"]
            or r["status"] not in ("complete", "failed_call_then_continued")
            or str(r["valid"]) != saved[r["problem_id"]]["valid"]
            or r["plan"] != saved[r["problem_id"]]["plan"]
            or str(r["llm_calls"]) != saved[r["problem_id"]]["llm_calls"]]
    print(f"Run 1 replay: {len(run1)} problems, {sum(r['valid'] for r in run1)} valid, "
          f"{sum(r['status'] != 'complete' for r in run1)} with a failed call, "
          f"{len(mism)} differ from rap_s0_results.csv (valid, plan, calls, failed calls)")
    if mism:
        print("First differences:", mism[:10])
        print("Replay does not reproduce run 1 exactly, so the run 2 list cannot be trusted. Stopping.")
        return 1

    # 2) Run 2: which problems have every reply in the cache?
    run2 = replay(ns, "rap_s1", 1)
    # Strict rule for run 2: only problems with EVERY reply in the cache count as completed.
    # "failed_call_then_continued" is not proof in run 2: the same prompt can appear in several
    # problems, so a later "hit" may come from another problem's saved reply. Those IDs are
    # written to a separate file and NOT counted.
    done = [r for r in run2 if r["status"] == "complete"]
    uncertain = [r for r in run2 if r["status"] == "failed_call_then_continued"]
    from collections import Counter
    print("Run 2 status counts:", dict(Counter(r["status"] for r in run2)))
    _write_new(OUT / f"rap_run2_uncertain_ids{sfx}.txt",
               "# Run 2 problems with some replies missing but later replies cached. Not counted as completed.\n"
               "# problem_id, missing replies\n"
               + "".join(f"{r['problem_id']},{r['cache_misses']}\n" for r in uncertain))
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(run2[0]))
    w.writeheader(); w.writerows(run2)
    _write_new(OUT / f"rap_run2_replay{sfx}.csv", buf.getvalue())
    _write_new(OUT / f"rap_run2_completed_ids{sfx}.txt", "".join(r["problem_id"] + "\n" for r in done))
    print(f"Run 2 replay: {len(done)} of {len(run2)} problems finished in the original run; "
          f"{sum(r['valid'] for r in done)} valid among them.")
    used = sum(r["llm_calls"] for r in done)
    print(f"Saved: {OUT.relative_to(ROOT)}/rap_run2_completed_ids{sfx}.txt and rap_run2_replay{sfx}.csv "
          f"(meter calls in completed problems: {used})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
