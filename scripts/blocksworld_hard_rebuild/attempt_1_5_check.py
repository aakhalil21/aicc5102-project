"""Offline check of why model-written attempts 1 and 5 solve 0/100 (Part 3 of the rebuild). No model or API calls.

    python -m scripts.blocksworld_hard_rebuild.attempt_1_5_check

1. Static proof that `state == goal_state` can never be true on the 100 sampled problems.
2. The notebook's heuristic unit test (cell 40, tos_heuristic_test) on the recovered attempt 1 and 5 code:
   (a) as generated, (b) with only is_goal_state replaced by a subset test.
3. Model calls per attempt, from the tos_generate source (cell 40) and the saved feedback rounds (cell 68).
Writes results/blocksworld_hard_rebuild_v1/attempt_1_5_check.json and .md.
"""
from __future__ import annotations

from . import guard

guard.install()

import ast  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402

from . import nbcode as nb  # noqa: E402
from . import rebuild  # noqa: E402

OUT_JSON = rebuild.OUT / "attempt_1_5_check.json"
OUT_MD = rebuild.OUT / "attempt_1_5_check.md"
HAND = ("arm-empty", "holding ")


# ------------------------------------------------------------------ 1. static proof
def hand_fact(node):
    """True if an AST argument is the literal "arm-empty" or an f-string starting with "holding "."""
    if isinstance(node, ast.Constant) and node.value == "arm-empty":
        return True
    if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.Constant):
        return str(node.values[0].value).startswith("holding ")
    return False


def successor_appends_keep_hand_fact(code):
    """Every `<list>.append(V)` in the successor function sits in a block whose last add/remove of a hand fact on V is
    an add of "arm-empty" or "holding <x>". Returns (ok, list of (line, detail))."""
    tree = ast.parse(code)
    findings, ok = [], True
    for block_owner in ast.walk(tree):
        for field in ("body", "orelse"):
            block = getattr(block_owner, field, None)
            if not isinstance(block, list):
                continue
            for i, stmt in enumerate(block):
                call = stmt.value if isinstance(stmt, ast.Expr) else None
                if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "append"
                        and len(call.args) == 1 and isinstance(call.args[0], ast.Name)):
                    continue
                var = call.args[0].id
                last = None
                for prev in block[:i]:
                    c = prev.value if isinstance(prev, ast.Expr) else None
                    if (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and isinstance(c.func.value, ast.Name)
                            and c.func.value.id == var and c.func.attr in ("add", "remove") and c.args and hand_fact(c.args[0])):
                        last = (c.func.attr, ast.unparse(c.args[0]))
                good = last is not None and last[0] == "add"
                ok &= good
                findings.append({"line": stmt.lineno, "appends": var, "last_hand_fact_operation": last, "ok": good})
    return ok and bool(findings), findings


def static_proof():
    sampled = [nb.BW_BY_ID[i] for i in nb.BW_SUBSET]
    init_has_hand = all(("handempty",) in p["init"] for p in sampled)
    init_has_clear = all(any(a[0] == "clear" for a in p["init"]) for p in sampled)
    goals_only_on = all(p["goal"] and all(a[0] == "on" for a in p["goal"]) for p in sampled)
    encoded_goals_only_on = all(all(s.startswith("on ") for s in nb._str_set(p["goal"])) for p in sampled)
    # The encoding the goal test sees (cell 32): ("handempty",) <-> "arm-empty", ("holding", x) <-> "holding x".
    encoding = {"arm-empty -> atom": sorted(nb.bw_strings_to_atoms(["arm-empty"])), "holding a -> atom": sorted(nb.bw_strings_to_atoms(["holding a"])),
                "atoms -> strings": nb.bw_atoms_to_strings(frozenset({("handempty",), ("holding", "a")}))}
    # Domain rules (cell 10): every action swaps the hand fact.
    rules = {}
    for action, state in ((("pick-up", "a"), {("clear", "a"), ("ontable", "a"), ("handempty",)}),
                          (("unstack", "a", "b"), {("on", "a", "b"), ("clear", "a"), ("handempty",), ("ontable", "b")}),
                          (("put-down", "a"), {("holding", "a"), ("ontable", "b"), ("clear", "b")}),
                          (("stack", "a", "b"), {("holding", "a"), ("clear", "b"), ("ontable", "b")})):
        nxt, _ = nb.bw_apply(frozenset(state), action)
        rules[" ".join(action)] = sorted(" ".join(a) for a in nxt if a[0] in ("handempty", "holding"))
    attempts = {}
    for k in (1, 5):
        code = (rebuild.RECOVERED / f"attempt_{k:02d}" / "successor.py").read_text(encoding="utf-8")
        goal = (rebuild.RECOVERED / f"attempt_{k:02d}" / "goal.py").read_text(encoding="utf-8")
        ok, findings = successor_appends_keep_hand_fact(code)
        attempts[f"attempt_{k:02d}"] = {"goal_code": goal, "every_successor_has_hand_fact": ok, "appends": findings}
    proof = all([init_has_hand, init_has_clear, goals_only_on, encoded_goals_only_on] +
                [a["every_successor_has_hand_fact"] for a in attempts.values()])
    return {"proved": proof, "sampled_problems": len(sampled), "init_has_handempty_all_100": init_has_hand,
            "init_has_a_clear_fact_all_100": init_has_clear, "goals_only_on_all_100": goals_only_on,
            "encoded_goals_only_on_strings_all_100": encoded_goals_only_on, "encoding": encoding,
            "domain_rule_hand_fact_after_each_action": rules, "model_successors": attempts}


# ------------------------------------------------------------------ 2. heuristic unit test
def heuristic_tests(config):
    subset_goal = (rebuild.RECOVERED / "attempt_02" / "goal.py").read_text(encoding="utf-8")
    out = {"subset_goal_used_for_b": subset_goal, "pythonhashseed": rebuild.MAIN_SEED}
    for k in (1, 5):
        folder = f"attempt_{k:02d}"
        base = {"mode": "heuristic_test", "code_dir": str(rebuild.RECOVERED / folder),
                "code_sha256": config["recovered_code"]["files"][folder]}
        a = rebuild.run_worker({**base, "label": f"{folder} (a)"}, rebuild.MAIN_SEED)
        b = rebuild.run_worker({**base, "label": f"{folder} (b)", "goal_override": subset_goal}, rebuild.MAIN_SEED)
        for r in (a, b):
            if not r.get("ok"):
                raise RuntimeError(f"heuristic test failed to run: {r}")
        out[folder] = {"a_as_generated": a["result"], "a_seconds": round(a["seconds"], 1),
                       "b_goal_replaced_by_subset_test": b["result"], "b_seconds": round(b["seconds"], 1)}
        if not a["result"]["ok"]:
            out[folder]["feedback_message_the_notebook_would_send"] = (
                "FEEDBACK: " + a["result"]["example"] + " Please rewrite the heuristic function. Provide only the python code.")
    return out


# ------------------------------------------------------------------ 3. model calls
def model_calls():
    cell = json.loads(rebuild.NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    src = "".join(cell[40]["source"])
    gen = src[src.index("def tos_generate"):src.index("def tos_ours_run")]
    call_lines = [l.strip() for l in gen.split("\n") if "meter.call(" in l]
    saved = "".join("".join(o.get("text", "")) for o in cell[68]["outputs"] if o.get("output_type") == "stream")
    rounds = {int(k): (int(s), int(h)) for k, s, h in re.findall(
        r"^attempt (\d+): successor feedback rounds = (\d+) .*?heuristic feedback rounds = (\d+)", saved, re.M)}
    per_attempt = {f"attempt_{k:02d}": {"successor_feedback_rounds": s, "heuristic_feedback_rounds": h, "model_calls": 3 + s + h}
                   for k, (s, h) in sorted(rounds.items())}
    return {"meter_call_lines_in_tos_generate": call_lines,
            "rule": "2 calls (successor, goal) + 1 per successor feedback round + 1 heuristic call + 1 per heuristic feedback round = 3 + rounds",
            "per_attempt": per_attempt, "rounds_source": "cell 68 saved output (status line of each attempt)"}


def main():
    config = rebuild.prepare()
    result = {"static_proof": static_proof(), "heuristic_unit_test": heuristic_tests(config), "model_calls": model_calls(), "api_calls": 0}
    OUT_JSON.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    sp, ht, mc = result["static_proof"], result["heuristic_unit_test"], result["model_calls"]
    md = ["# Attempts 1 and 5: why they solve 0/100 (offline check)", "",
          "Rebuild Part 3. No model or API call. Details: [`attempt_1_5_check.json`](attempt_1_5_check.json).", "",
          "## 1. Static proof: `state == goal_state` is never true", "",
          f"Result: **{'proved' if sp['proved'] else 'NOT proved'}** for all {sp['sampled_problems']} sampled problems.", "",
          "1. The goal test compares the encoded state with the encoded goal (cell 32 adapter `_str_set`). "
          f"All 100 sampled goals contain only `on` facts, so the encoded goal contains only `on x y` strings ({sp['encoded_goals_only_on_strings_all_100']}).",
          f"2. Every sampled initial state contains `handempty` ({sp['init_has_handempty_all_100']}), encoded as `arm-empty`. "
          "The initial state is therefore not equal to the goal.",
          "3. Every state the search reaches after that is produced by the attempt's own successor function. In both functions, "
          "every successor appended to the result list has, as its last hand-related operation, `add(\"arm-empty\")` or "
          f"`add(f\"holding {{block}}\")` (AST check: attempt 1 {sp['model_successors']['attempt_01']['every_successor_has_hand_fact']}, "
          f"attempt 5 {sp['model_successors']['attempt_05']['every_successor_has_hand_fact']}; every `append` is listed in the JSON). "
          "Decoding and encoding keep these facts (`arm-empty` <-> `handempty`, `holding x` <-> `holding x`).",
          "4. So every state the search can test contains a non-`on` string, while the goal contains only `on` strings: "
          "the two sets are never equal, on any of the 100 problems and at any depth. The same holds under the domain rules "
          f"(cell 10): after each action the state holds exactly one hand fact ({sp['domain_rule_hand_fact_after_each_action']}).",
          "", "This also explains the saved BFS line `0s`: on the five 4-block problems BFS exhausts all 125 reachable states "
          "without a goal, the whole size fails, and run_tos skips every larger size.", "",
          "## 2. Was the heuristic feedback misdirected?", "",
          "The notebook's heuristic unit test (`tos_heuristic_test`, cell 40) was run offline on the recovered code, "
          f"PYTHONHASHSEED={ht['pythonhashseed']}. Variant (b) replaces only the goal test, with attempt 2's model-written subset test "
          f"(`{ht['subset_goal_used_for_b'].strip().splitlines()[-1].strip()}`).", "",
          "| Attempt | (a) as generated | (b) goal test replaced |", "| --- | --- | --- |"]
    for k in ("attempt_01", "attempt_05"):
        a, b = ht[k]["a_as_generated"], ht[k]["b_goal_replaced_by_subset_test"]
        md.append(f"| {k[-1]} | {'passes' if a['ok'] else 'fails: ' + repr(a['example'])} | {'passes' if b['ok'] else 'fails: ' + repr(b['example'])} |")
    md += ["", "Only the final heuristic of each attempt is known (printed in cell 68); the two earlier heuristics that also failed "
           "were not printed, so they cannot be tested.", "",
           "## 3. Model calls per attempt", "", "The `meter.call` lines in `tos_generate` (cell 40):", ""]
    labels = ["successor prompt (once)", "goal-test prompt (once)",
              "successor feedback (once per round, inside the successor `while True` loop)",
              "heuristic prompt (once)", "heuristic feedback (once per round, inside the heuristic `while True` loop)"]
    lines = mc["meter_call_lines_in_tos_generate"]
    if len(lines) != len(labels):
        raise RuntimeError(f"expected {len(labels)} meter.call lines in tos_generate, found {len(lines)}")
    md += [f"- {label}: `{line}`" for label, line in zip(labels, lines)]
    md += ["", f"Rule: {mc['rule']}.", "", "| Attempt | Successor feedback rounds | Heuristic feedback rounds | Model calls |",
           "| --- | ---: | ---: | ---: |"]
    md += [f"| {k[-1]} | {v['successor_feedback_rounds']} | {v['heuristic_feedback_rounds']} | {v['model_calls']} |" for k, v in mc["per_attempt"].items()]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"proved": sp["proved"], "heuristic": {k: {"a": ht[k]["a_as_generated"], "b": ht[k]["b_goal_replaced_by_subset_test"]} for k in ("attempt_01", "attempt_05")},
                      "calls": mc["per_attempt"], "call_lines": mc["meter_call_lines_in_tos_generate"]}, indent=1))


if __name__ == "__main__":
    main()
