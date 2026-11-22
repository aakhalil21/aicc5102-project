"""Offline check of the goal tests that our model wrote for the BlocksWorld hard set (ToS-ours, attempts 1-5).

Same partial-goal tests as scripts/check_blocksworld_fresh_goal.py (502 set). The generation loop in
notebooks/04_haleema_blocksworld_hard100.ipynb unit-tests the successor function and the heuristic, but never the
goal test. A goal test written as `state == goal_state` can never succeed: all 850 hard goals list only "on"
facts, while a real state also has clear / on-table / arm-empty facts. GBFS and BFS then find nothing, and the
heuristic test (GBFS must solve 10 small problems) fails too, so the heuristic feedback blamed the heuristic.

Reads results/blocksworld_hard/tos_ours/attempt_0X/goal_final.py. If that folder is not in this checkout yet, the
goal code is read from the saved output of RUN CELL 4 in the notebook instead, and the CSV says so ("source").
Expected: attempts 2-4 pass, attempts 1 and 5 fail.

No API calls. Output: results/_derived/blocksworld_hard/ours_goal_check.csv
"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OURS = ROOT / "results" / "blocksworld_hard" / "tos_ours"
NOTEBOOK = ROOT / "notebooks" / "04_haleema_blocksworld_hard100.ipynb"
OUT = ROOT / "results" / "_derived" / "blocksworld_hard" / "ours_goal_check.csv"

TESTS = [
    ("partial_goal_in_larger_state", {"on a b", "clear a", "on-table b", "arm-empty"}, {"on a b"}, True),
    ("goal_not_satisfied", {"on b a", "clear b", "on-table a", "arm-empty"}, {"on a b"}, False),
    ("state_equals_goal", {"on a b"}, {"on a b"}, True),
]


def goal_test_results(src):
    """Run the partial-goal tests on goal-test source code. Returns {test name: ok, ..., 'passes': all ok}."""
    ns = {}
    exec(compile(src, "goal_final", "exec"), ns)
    fn = ns.get("is_goal_state") or next(v for k, v in ns.items() if callable(v) and "goal" in k.lower())
    res = {}
    for name, state, goal, expected in TESTS:
        try:
            res[name] = bool(fn(set(state), set(goal))) == expected
        except Exception:
            res[name] = False
    res["passes"] = all(res.values())
    return res


def goal_codes_from_notebook():
    """Goal code per attempt, from the saved output of RUN CELL 4 (prints each attempt's generated code)."""
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    for c in nb["cells"]:
        if c["cell_type"] == "code" and "RUN CELL 4" in "".join(c["source"]):
            text = "".join("".join(o.get("text", "")) for o in c.get("outputs", []))
            parts = re.split(r"^attempt (\d+): ", text, flags=re.M)[1:]
            out = {}
            for k, body in zip(parts[::2], parts[1::2]):
                m = re.search(r"---- generated goal test code \(review it\) ----\n(.*?)---- generated heuristic", body, re.S)
                if m:
                    out[int(k)] = m.group(1).strip() + "\n"
            return out
    return {}


def main():
    rows = []
    from_nb = None
    for attempt in range(1, 6):
        f = OURS / f"attempt_{attempt:02d}" / "goal_final.py"
        if f.is_file():
            src, source = f.read_text(encoding="utf-8"), str(f.relative_to(ROOT)).replace("\\", "/")
        else:
            from_nb = goal_codes_from_notebook() if from_nb is None else from_nb
            if attempt not in from_nb:
                continue
            src, source = from_nb[attempt], "saved notebook output of RUN CELL 4 (goal_final.py not in this checkout)"
        r = goal_test_results(src)
        note = ("Accepts a partial goal inside a larger state." if r["passes"] else
                "Fails the partial-goal test (state == goal_state). Every hard-set goal lists only 'on' facts, so the "
                "goal is never reached: BFS and GBFS solve 0/100, and the heuristic test fails for the same reason.")
        rows.append({"attempt": attempt, "source": source, "goal_source": src.strip().replace("\n", " | "),
                     **{k: v for k, v in r.items() if k != "passes"}, "passes_goal_check": r["passes"], "note": note})
        print(attempt, "PASS" if r["passes"] else "FAIL", "|", src.strip().splitlines()[-1].strip(), "|", source)
    if not rows:
        raise SystemExit("No goal tests found (neither results/blocksworld_hard/tos_ours/ nor the notebook output).")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print("Saved:", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
