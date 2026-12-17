"""Goal unit tests for the 502-set fresh ToS goal function. Same design as scripts/blocksworld_hard_rebuild/goal_tests.py.

What a goal test should mean: every goal fact holds in the state (notebook 03's goal_subset, cell 37).

  accept   : the final state of a validated plan (every goal fact holds, plus the usual other facts) -> must be True
  reject   : the state one action before the end of that plan (a legal state that misses a goal fact) -> must be False
  initial  : all 502 initial states -> must agree with goal_subset

The goal function is called exactly as the search calls it: through notebook 03's cell 41 adapter with the string-set
encoding that tos_fresh_run uses (bw_make_tos_variant(..., _str_set, bw_strings_to_atoms, _str_set)).

The plans come from the Step 1 harness run of fresh attempt 1 (results/blocksworld_goal_repair_502_v1/runs/harness_fresh01.jsonl,
plans validated by cell 43). Problems are taken in (block count, number) order and every 20th is used, so the first case
is a 4-block problem and the 26 cases cover 4 and 5 blocks.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import nbcode03 as nb

ROOT = nb.ROOT
OUT = ROOT / "results/blocksworld_goal_repair_502_v1"
PLANS = OUT / "runs/harness_fresh01.jsonl"
SAVED = ROOT / "results/blocksworld/fresh_tos"
EVERY = 20


def _sorted_ids():
    return sorted(nb.BW_SUBSET, key=lambda pid: (len(nb.BW_BY_ID[pid]["objects"]), int(pid.split("-")[1])))


def _plan_states(p, plan):
    states = [p["init"]]
    for a in plan:
        nxt, why = nb.bw_apply(states[-1], tuple(a))
        if nxt is None:
            raise RuntimeError(f"Saved plan for {p['id']} is not applicable: {why}")
        states.append(nxt)
    return states


def build_cases():
    plans = {}
    for line in PLANS.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["valid"]:
            plans[r["problem_id"]] = json.loads(r["plan"])
    ids = _sorted_ids()
    cases = {"accept": [], "reject": [], "initial": []}
    for pid in ids[::EVERY]:
        p = nb.BW_BY_ID[pid]
        states = _plan_states(p, plans[pid])
        if not nb.goal_subset(p, states[-1]):
            raise RuntimeError(f"Final state of the plan for {pid} does not satisfy the goal")
        cases["accept"].append((pid, states[-1], True))
        before = next((s for s in reversed(states[:-1]) if not nb.goal_subset(p, s)), None)
        if before is not None:                      # a plan of length 0 would have no earlier state
            cases["reject"].append((pid, before, False))
    for pid in ids:
        p = nb.BW_BY_ID[pid]
        cases["initial"].append((pid, p["init"], nb.goal_subset(p, p["init"])))
    return cases


def _show(state):
    return "{" + ", ".join(repr(x) for x in sorted(nb.bw_atoms_to_strings(state))) + "}"


def _message(p, state, got, want):
    s, g = _show(state), _show(p["goal"])
    if want and got is False:
        return (f"is_goal_state(state, goal_state) returned False for the state {s} with goal_state {g}, but the state "
                "contains every goal fact. The goal only lists some facts; other true facts may also be present.")
    if not want and got is True:
        missing = sorted(set(nb.bw_atoms_to_strings(p["goal"])) - set(nb.bw_atoms_to_strings(state)))
        return (f"is_goal_state(state, goal_state) returned True for the state {s} with goal_state {g}, but the goal "
                f"fact(s) {missing} are not in the state.")
    return f"is_goal_state(state, goal_state) returned {got!r} for the state {s} with goal_state {g}; it must return {want!r}."


def run_goal_tests(goal_code, cases=None):
    cases = cases or build_cases()
    try:
        ns = {}
        exec(goal_code, ns)                                   # same loading as tos_load_functions (cell 52), goal part
        import re
        name = next((n for n in re.findall(r"^def (\w+)\(", goal_code, re.M) if "goal" in n.lower()),
                    re.findall(r"^def (\w+)\(", goal_code, re.M)[0])
        goal_fn = ns[name]
    except Exception as e:
        msg = f"the code could not be loaded: {type(e).__name__}: {e}"
        return {"ok": False, "first_failure": msg, "groups": {}}
    _, is_goal = nb.bw_make_tos_variant(None, goal_fn, nb._str_set, nb.bw_strings_to_atoms, nb._str_set)
    groups, first = {}, None
    for gname, items in cases.items():
        failed, example = 0, None
        for pid, state, want in items:
            p = nb.BW_BY_ID[pid]
            try:
                got = is_goal(p, state)
            except Exception as e:
                got, msg = None, (f"is_goal_state(state, goal_state) raises {type(e).__name__}: {e} for the state "
                                  f"{_show(state)} with goal_state {_show(p['goal'])}.")
            else:
                msg = None if isinstance(got, bool) and got == want else _message(p, state, got, want)
            if msg is not None:
                failed += 1
                example = example or {"problem_id": pid, "message": msg}
        groups[gname] = {"cases": len(items), "failed": failed, "passed": len(items) - failed,
                         "expected_true": sum(w for _, _, w in items), "first_failure": example}
        if example and first is None:
            first = example["message"]
    return {"ok": all(g["failed"] == 0 for g in groups.values()), "first_failure": first, "groups": groups}


def saved_goal(attempt):
    return (SAVED / f"attempt_{attempt:02d}" / "goal_final.py").read_text(encoding="utf-8")
