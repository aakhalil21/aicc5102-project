"""Offline check of the three saved fresh ToS goal functions for BlocksWorld (item 13).

The automatic check during fresh ToS generation only tested the successor function.
A correct BlocksWorld goal test must accept any state that CONTAINS all goal facts
(goals are partial: they list only some facts). Here we test:
  1. partial goal satisfied by a larger state      -> must return True
  2. goal not satisfied (wrong tower)               -> must return False
  3. state exactly equal to the goal facts          -> must return True
We also check, from the 502 PDDL files, that every goal lists only "on" facts, so a
full real state (which also has clear/on-table/arm-empty facts) can never be equal to
the goal set.

No API calls. The saved functions are only read and run on tiny test states.
The original 0/502 result for attempt 2 (tos_fresh02_all502.csv) is not changed.
Output: results/_derived/blocksworld/fresh_goal_check.csv
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRESH = ROOT / "results" / "blocksworld" / "fresh_tos"
OUT = ROOT / "results" / "_derived" / "blocksworld" / "fresh_goal_check.csv"

TESTS = [
    ("partial_goal_in_larger_state", {"on a b", "clear a", "on-table b", "arm-empty"}, {"on a b"}, True),
    ("goal_not_satisfied", {"on b a", "clear b", "on-table a", "arm-empty"}, {"on a b"}, False),
    ("state_equals_goal", {"on a b"}, {"on a b"}, True),
]


def goal_facts_only_on():
    files = sorted((ROOT / "data" / "blocksworld" / "blocks_instances").glob("*.pddl"))
    only_on = 0
    for f in files:
        text = f.read_text(encoding="utf-8").lower()
        goal = text[text.index(":goal"):]
        preds = re.findall(r"\(\s*([a-z-]+)", goal)
        preds = [p for p in preds if p not in ("and", ":goal")]
        only_on += all(p == "on" for p in preds)
    return only_on, len(files)


def main():
    only_on, total = goal_facts_only_on()
    print(f"Goals that list only 'on' facts: {only_on}/{total}")
    rows = []
    for attempt in (1, 2, 3):
        src = (FRESH / f"attempt_0{attempt}" / "goal_final.py").read_text(encoding="utf-8")
        ns = {}
        exec(compile(src, f"goal_final_attempt_{attempt}", "exec"), ns)
        fn = ns["is_goal_state"]
        results = {}
        for name, state, goal, expected in TESTS:
            got = bool(fn(set(state), set(goal)))
            results[name] = got == expected
        passed = all(results.values())
        note = ("Accepts a partial goal inside a larger state." if passed else
                "Uses state == goal_state. A real state also has clear/on-table/arm-empty facts, and "
                f"{only_on}/{total} goals list only 'on' facts, so the goal can never be reached: "
                "explains the 0/502 result.")
        rows.append({"attempt": attempt, "goal_source": src.strip().replace("\n", " | "),
                     **{k: v for k, v in results.items()}, "passes_goal_check": passed, "note": note})
        print(attempt, "PASS" if passed else "FAIL", results)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print("Saved:", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
