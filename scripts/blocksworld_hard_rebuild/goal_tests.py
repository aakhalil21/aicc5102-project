"""Goal unit tests for the hard BlocksWorld ToS goal function (goal-test repair, step 1). Local only, no API.

What a goal test should mean: every goal fact holds in the state (a subset check, the notebook's own goal_subset,
cell 12). The tests do not look at any particular implementation:

  accept   : the final state of a validated plan (every goal fact holds, plus the usual other facts) -> must be True
  reject   : the state one action before the end of that plan (a legal state, missing a goal fact) -> must be False
  initial  : all 100 initial states -> must agree with goal_subset

The goal function is called exactly as the search calls it: through the cell 32 adapter
bw_make_tos_variant(..., encode=_str_set, decode=bw_strings_to_atoms, encode_goal=_str_set), i.e.
is_goal_state(set of state strings, set of goal strings).

The plans come from the rebuild's validated attempt 2 GBFS solutions (results/blocksworld_hard_rebuild_v1/, seed 0).
Problems are taken in (block count, id) order and every 5th is used for accept/reject, so the first case is a
4-block problem and the 20 cases cover 4-20 blocks.

    python -m scripts.blocksworld_hard_rebuild.goal_tests            # all five recovered goal functions
    python -m scripts.blocksworld_hard_rebuild.goal_tests --stdin    # one goal function (code on stdin), JSON out
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

from . import nbcode as nb

ROOT = nb.ROOT
REBUILD_PLANS = ROOT / "results/blocksworld_hard_rebuild_v1/runs/main_seed0/ours02_gbfs.jsonl"
RECOVERED = ROOT / "results/_derived/blocksworld_hard/recovered_tos_ours"
OUT = ROOT / "results/blocksworld_hard_goal_repair_v1"
EVERY = 5


def _sorted_ids():
    return sorted(nb.BW_SUBSET, key=lambda pid: (nb.BLOCKS[pid], int(pid.split("-")[1])))


def _plan_states(p, plan):
    states = [p["init"]]
    for a in plan:
        nxt, why = nb.bw_apply(states[-1], tuple(a))
        if nxt is None:
            raise RuntimeError(f"Saved plan for {p['id']} is not applicable: {why}")
        states.append(nxt)
    return states


def build_cases():
    """Deterministic cases. Each truth value is checked with the notebook's goal_subset."""
    plans = {}
    for line in REBUILD_PLANS.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if not r["valid"]:
            raise RuntimeError(f"Rebuild plan for {r['problem_id']} is not valid")
        plans[r["problem_id"]] = json.loads(r["plan"])
    ids = _sorted_ids()
    if set(ids) != set(plans):
        raise RuntimeError("Rebuild plans do not cover the 100 sampled problems")
    cases = {"accept": [], "reject": [], "initial": []}
    for pid in ids[::EVERY]:
        p = nb.BW_BY_ID[pid]
        states = _plan_states(p, plans[pid])
        if not nb.goal_subset(p, states[-1]):
            raise RuntimeError(f"Final state of the saved plan for {pid} does not satisfy the goal")
        cases["accept"].append((pid, states[-1], True))
        before = next(s for s in reversed(states[:-1]) if not nb.goal_subset(p, s))   # normally states[-2]
        cases["reject"].append((pid, before, False))
    for pid in ids:
        p = nb.BW_BY_ID[pid]
        cases["initial"].append((pid, p["init"], nb.goal_subset(p, p["init"])))
    return cases


def _show(state):
    """A state or goal as a Python set literal of strings (the representation the prompt asks for), sorted."""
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
    """Run every case. Returns counts per group, the first failure message per group, and ok."""
    cases = cases or build_cases()
    try:
        goal_fn = nb._load_fn(goal_code, "goal")                       # cell 40 loader
    except Exception as e:
        msg = f"the code could not be loaded: {type(e).__name__}: {e}"
        return {"ok": False, "load_error": msg, "first_failure": msg, "groups": {}}
    _, is_goal = nb.bw_make_tos_variant(None, goal_fn, nb._str_set, nb.bw_strings_to_atoms, nb._str_set)   # cell 32 adapter
    groups, first = {}, None
    for name, items in cases.items():
        failed, example = 0, None
        for pid, state, want in items:
            p = nb.BW_BY_ID[pid]
            try:
                got = is_goal(p, state)
            except Exception as e:
                got, msg = None, (f"is_goal_state(state, goal_state) raises {type(e).__name__}: {e} for the state "
                                  f"{_show(state)} with goal_state {_show(p['goal'])}.")
            else:
                msg = None if bool(got) == want and isinstance(got, bool) else _message(p, state, got, want)
            if msg is not None:
                failed += 1
                example = example or {"problem_id": pid, "message": msg}
        groups[name] = {"cases": len(items), "failed": failed, "passed": len(items) - failed,
                        "expected_true": sum(w for _, _, w in items), "first_failure": example}
        if example and first is None:
            first = example["message"]
    return {"ok": all(g["failed"] == 0 for g in groups.values()), "first_failure": first, "groups": groups}


def recovered_goal(attempt):
    return (RECOVERED / f"attempt_{attempt:02d}" / "goal.py").read_text(encoding="utf-8")


def report_recovered():
    cases = build_cases()
    out = {"rule": "subset check: every goal fact holds in the state (cell 12 goal_subset)",
           "plans_from": str(REBUILD_PLANS.relative_to(ROOT)).replace("\\", "/"),
           "accept_reject_problems": [pid for pid, _, _ in cases["accept"]],
           "attempts": {}}
    for k in range(1, 6):
        code = recovered_goal(k)
        out["attempts"][f"attempt_{k:02d}"] = {"goal_code": code, **run_goal_tests(code, cases)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "goal_tests_recovered.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    lines = ["# Goal unit tests on the five recovered goal functions (no model calls)", "",
             f"Rule: {out['rule']}. Accept/reject cases: {len(cases['accept'])} problems (every {EVERY}th in block-count "
             f"order, 4-20 blocks), final state and the state one action before the end of the rebuild's validated "
             f"attempt 2 GBFS plan. Initial states: all 100 (goal holds in {sum(w for _, _, w in cases['initial'])} of them).",
             "", "| Attempt | Goal code | Accept (must be True) | Reject (must be False) | Initial (= subset) | Result |",
             "| --- | --- | ---: | ---: | ---: | --- |"]
    for name, a in out["attempts"].items():
        body = " ".join(l.strip() for l in a["goal_code"].strip().splitlines()[1:])
        g = a["groups"]
        lines.append(f"| {name[-1]} | `{body}` | {g['accept']['passed']}/{g['accept']['cases']} | {g['reject']['passed']}/{g['reject']['cases']} | "
                     f"{g['initial']['passed']}/{g['initial']['cases']} | {'pass' if a['ok'] else 'FAIL'} |")
    lines += ["", "First failure message per failing attempt:", ""]
    for name, a in out["attempts"].items():
        if not a["ok"]:
            lines.append(f"- {name}: {a['first_failure']}")
    (OUT / "goal_tests_recovered.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for name, a in out["attempts"].items():
        g = a["groups"]
        print(f"{name}: {'pass' if a['ok'] else 'FAIL'} | accept {g['accept']['passed']}/{g['accept']['cases']} "
              f"reject {g['reject']['passed']}/{g['reject']['cases']} initial {g['initial']['passed']}/{g['initial']['cases']}")
        if not a["ok"]:
            print("   ", a["first_failure"])
    return out


if __name__ == "__main__":
    from . import guard
    guard.install()
    if sys.argv[1:] == ["--stdin"]:
        sys.stdout.write(json.dumps(run_goal_tests(sys.stdin.read())))
    elif not sys.argv[1:]:
        report_recovered()
    else:
        raise SystemExit("Use: goal_tests [--stdin]")
