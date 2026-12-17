"""Notebook 03 code (notebooks/03_haleema_blocksworld_completed_v6.ipynb), copied verbatim, statement by statement.

Generated from the notebook cells; test_repair_offline.py checks every statement under a '# ==== notebook 03 cell N'
header with ast.dump against that cell. Only the '# ==== glue' sections are ours: the repo root, the output folder
(run_variant writes its CSV to BW_RESULTS, which must never be results/blocksworld/), a read-only check of the
saved subset, and fresh_variant (the two lines of tos_fresh_run that build the search variant).
No client, no prompt sending and no paid code is copied here.
"""

# ==== notebook 03 cell 13: paths and imports ====
from pathlib import Path
import re, json, csv, hashlib
from collections import deque
from time import perf_counter

# ==== glue ====
ROOT = Path(__file__).resolve().parents[2]
BW_RESULTS = None      # set by the worker to a folder under results/blocksworld_goal_repair_502_v1/

# ==== notebook 03 cell 13 (continued) ====
BW_DATA = ROOT / "data/blocksworld"
BW_INSTANCES = sorted((BW_DATA / "blocks_instances").glob("*.pddl"))


# ==== notebook 03 cell 15: problem parser ====
def bw_parse_problem(path):
    text = path.read_text().lower()

    objects = re.search(r"\(:objects\s+(.*?)\)", text, re.S).group(1).split()

    init_block = re.search(r"\(:init(.*?)\)\s*\(:goal", text, re.S).group(1)
    goal_block = re.search(r"\(:goal\s*\(and(.*)\)\s*\)\s*\)", text, re.S).group(1)

    def atoms(block):
        found = re.findall(r"\(([a-z\-]+)((?:\s+[a-z0-9_\-]+)*)\s*\)", block)
        return frozenset((pred, *args.split()) for pred, args in found)

    init, goal = atoms(init_block), atoms(goal_block)
    return {"id": path.stem, "objects": tuple(objects),
            "init": init, "goal": goal}

BW_PROBLEMS = [bw_parse_problem(p) for p in BW_INSTANCES]

assert len({p["id"] for p in BW_PROBLEMS}) == len(BW_PROBLEMS)



# ==== notebook 03 cell 17: parse check ====
from collections import Counter

def bw_check_parsed(p):
    objs, init = set(p["objects"]), p["init"]
    assert p["goal"], f"{p['id']}: empty goal"
    for atom in init | p["goal"]:
        assert all(a in objs for a in atom[1:]), f"{p['id']}: unknown object in {atom}"
    assert ("handempty",) in init, f"{p['id']}: hand not empty at start"
    for o in objs:
        support = [a for a in init if a[:2] in {("ontable", o), ("on", o)}]
        assert len(support) == 1, f"{p['id']}: block {o} has {len(support)} supports"
        has_top = any(a[0] == "on" and a[2] == o for a in init)
        assert has_top != (("clear", o) in init), f"{p['id']}: clear({o}) inconsistent"

for p in BW_PROBLEMS:
    bw_check_parsed(p)



# ==== notebook 03 cell 19: plan validator (domain rules) ====
def bw_apply(state, action):
    """Apply one action using rules copied from domain.pddl.
    Returns (new_state, None) or (None, reason)."""
    name, *args = action
    s = set(state)

    if name == "pick-up":
        (x,) = args
        if not {("clear", x), ("ontable", x), ("handempty",)} <= s:
            return None, f"pick-up {x}: precondition failed"
        s -= {("clear", x), ("ontable", x), ("handempty",)}
        s |= {("holding", x)}

    elif name == "put-down":
        (x,) = args
        if ("holding", x) not in s:
            return None, f"put-down {x}: not holding"
        s -= {("holding", x)}
        s |= {("clear", x), ("handempty",), ("ontable", x)}

    elif name == "stack":
        x, y = args
        if not {("clear", y), ("holding", x)} <= s:
            return None, f"stack {x} {y}: precondition failed"
        s -= {("clear", y), ("holding", x)}
        s |= {("handempty",), ("clear", x), ("on", x, y)}

    elif name == "unstack":
        x, y = args
        if not {("on", x, y), ("clear", x), ("handempty",)} <= s:
            return None, f"unstack {x} {y}: precondition failed"
        s -= {("on", x, y), ("clear", x), ("handempty",)}
        s |= {("holding", x), ("clear", y)}

    else:
        return None, f"unknown action {name}"

    return frozenset(s), None

ARITY = {"pick-up": 1, "put-down": 1, "stack": 2, "unstack": 2}

def bw_validate_plan(problem, plan):
    out = {"valid": False, "failed_step": None, "reason": None, "plan_length": None}
    if plan is None:
        out["reason"] = "no plan"
        return out
    out["plan_length"] = len(plan)
    state = problem["init"]
    for i, action in enumerate(plan, 1):
        action = tuple(action)
        if not action or action[0] not in ARITY or len(action) != ARITY[action[0]] + 1:
            out.update(failed_step=i, reason=f"malformed action {action}")
            return out
        if any(a not in problem["objects"] for a in action[1:]):
            out.update(failed_step=i, reason="unknown object")
            return out
        state, reason = bw_apply(state, action)
        if state is None:
            out.update(failed_step=i, reason=reason)
            return out
    ok = problem["goal"] <= state
    out.update(valid=ok, reason=None if ok else "goal not satisfied")
    return out



# ==== notebook 03 cell 21: validator self-test ====
tiny = {"id": "tiny", "objects": ("a", "b"),
        "init": frozenset({("ontable","a"),("ontable","b"),
                           ("clear","a"),("clear","b"),("handempty",)}),
        "goal": frozenset({("on","a","b")})}

good = [("pick-up","a"), ("stack","a","b")]

assert bw_validate_plan(tiny, good)["valid"]

assert not bw_validate_plan(tiny, good[:1])["valid"]

assert not bw_validate_plan(tiny, [("stack","a","b")])["valid"]

assert not bw_validate_plan(tiny, [("pick-up","a"),("pick-up","b")])["valid"]



# ==== notebook 03 cell 23: problem order and subset ====
import random, hashlib

BW_PROBLEMS.sort(key=lambda p: int(p["id"].split("-")[-1]))

BW_BY_ID = {p["id"]: p for p in BW_PROBLEMS}

SUBSET_SEED = 2026

BW_SUBSET = [p["id"] for p in BW_PROBLEMS]

SUBSET_SIZE = len(BW_SUBSET)

BW_PILOT = sorted(random.Random(SUBSET_SEED).sample(BW_SUBSET, 25),   # 25 problems for cheap pilots / timing
                  key=lambda s: int(s.split("-")[-1]))

_subset = {"seed": SUBSET_SEED, "size": SUBSET_SIZE, "note": "whole dataset", "ids": BW_SUBSET, "pilot_ids": BW_PILOT}



# ==== notebook 03 cell 37: BFS, subset goal test, test oracle ====
def bw_bfs(problem, successors, is_goal, max_states=500_000, max_seconds=60):
    """successors(state) -> list of (action, next_state). State = frozenset of atoms."""
    t0 = perf_counter()
    start = problem["init"]
    parent = {start: None}
    queue = deque([start])
    expanded = generated = 0

    def finish(status, state=None):
        plan = None
        if status == "GOAL_FOUND":
            plan = []
            while parent[state] is not None:
                prev, action = parent[state]
                plan.append(action); state = prev
            plan.reverse()
        return {"status": status, "plan": plan, "expanded": expanded,
                "generated": generated, "seconds": perf_counter() - t0}

    while queue:
        if perf_counter() - t0 > max_seconds: return finish("TIME_LIMIT")
        state = queue.popleft()
        if is_goal(problem, state): return finish("GOAL_FOUND", state)
        expanded += 1
        for action, nxt in successors(problem, state):
            generated += 1
            if nxt in parent: continue
            if len(parent) >= max_states: return finish("STATE_LIMIT")
            parent[nxt] = (state, action)
            queue.append(nxt)
    return finish("SEARCH_EXHAUSTED")

def goal_subset(problem, state):
    return problem["goal"] <= state

def oracle_successors(problem, state):
    objs, out = problem["objects"], []
    cands = [("pick-up", o) for o in objs] + [("put-down", o) for o in objs]
    cands += [("stack", x, y) for x in objs for y in objs if x != y]
    cands += [("unstack", x, y) for x in objs for y in objs if x != y]
    for a in cands:
        nxt, why = bw_apply(state, a)
        if nxt is not None: out.append((a, nxt))
    return out



# ==== notebook 03 cell 41: adapters (string sets <-> atoms) ====
def bw_atoms_to_strings(state):
    out = []
    for a in sorted(state):
        if a[0] == "handempty":   out.append("arm-empty")
        elif a[0] == "ontable":   out.append(f"on-table {a[1]}")
        else:                     out.append(" ".join(a))
    return out

def bw_strings_to_atoms(strings):
    out = set()
    for s in strings:
        p = s.split()
        if p[0] == "arm-empty":   out.add(("handempty",))
        elif p[0] == "on-table":  out.add(("ontable", p[1]))
        else:                     out.add(tuple(p))
    return frozenset(out)

def bw_atoms_to_dict(state):
    d = {"clear": [], "on-table": [], "arm-empty": ("handempty",) in state, "holding": None, "on": []}
    for a in sorted(state):
        if a[0] == "clear":     d["clear"].append(a[1])
        elif a[0] == "ontable": d["on-table"].append(a[1])
        elif a[0] == "holding": d["holding"] = a[1]
        elif a[0] == "on":      d["on"].append((a[1], a[2]))
    return d

def bw_dict_to_atoms(d):
    out = set()
    if d["arm-empty"]:           out.add(("handempty",))
    if d["holding"] is not None: out.add(("holding", d["holding"]))
    out |= {("clear", b) for b in d["clear"]}
    out |= {("ontable", b) for b in d["on-table"]}
    out |= {("on", t, b) for t, b in d["on"]}
    return frozenset(out)

def bw_infer_action(before, after):
    """Recover the action from two consecutive states (our atoms)."""
    added, removed = after - before, before - after
    got = [a[1] for a in added if a[0] == "holding"]
    lost = [a[1] for a in removed if a[0] == "holding"]
    if len(got) == 1 and not lost:                       # hand was empty -> now holding x
        x = got[0]
        if ("ontable", x) in removed: return ("pick-up", x)
        for a in removed:
            if a[0] == "on" and a[1] == x: return ("unstack", x, a[2])
    if len(lost) == 1 and not got:                       # was holding x -> hand empty
        x = lost[0]
        if ("ontable", x) in added: return ("put-down", x)
        for a in added:
            if a[0] == "on" and a[1] == x: return ("stack", x, a[2])
    return ("unrecognised-transition",)

def bw_make_tos_variant(successor_fn, goal_fn, encode, decode, encode_goal):
    def successors(problem, state):
        return [(bw_infer_action(state, nxt), nxt)
                for nxt in map(decode, successor_fn(encode(state)))]
    def is_goal(problem, state):
        return goal_fn(encode(state), encode_goal(problem["goal"]))
    return successors, is_goal

_str_list = bw_atoms_to_strings

_str_set  = lambda s: set(bw_atoms_to_strings(s))



# ==== notebook 03 cell 43: run_variant (BFS limits 500,000 states / 60 s, validation, CSV) ====
def run_variant(name, successors, is_goal, max_states=500_000, max_seconds=60):
    rows = []
    for p in BW_PROBLEMS:
        r = bw_bfs(p, successors, is_goal, max_states, max_seconds)
        v = bw_validate_plan(p, r["plan"])
        rows.append({"problem_id": p["id"], "method": f"ToS {name}", "status": r["status"],
                     "valid": v["valid"], "reason": v["reason"], "plan_length": v["plan_length"],
                     "plan": json.dumps(r["plan"]), "expanded": r["expanded"],
                     "generated": r["generated"], "search_seconds": r["seconds"]})
    out = BW_RESULTS / f"tos_{name}_all502.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    solved = sum(r["valid"] for r in rows)
    limited = sum(r["status"] in {"TIME_LIMIT", "STATE_LIMIT"} for r in rows)
    print(f"{name}: valid {solved}/{len(rows)} | limit-hit {limited} | "
          f"time {sum(r['search_seconds'] for r in rows):.1f}s -> {out.name}")
    return rows



# ==== notebook 03 cell 52: fresh ToS prompts and code loading ====
TOS_SUCC_PROMPT = (
    "I am playing with a set of blocks where I need to arrange the blocks into stacks. Here are the actions I can do\n"
    "Pick up a block\nUnstack a block from on top of another block\nPut down a block\nStack a block on top of another block\n"
    "I have the following restrictions on my actions:\n"
    "I can only pick up or unstack one block at a time.\nI can only pick up or unstack a block if my hand is empty.\n"
    "I can only pick up a block if the block is on the table and the block is clear. A block is clear if the block has no other "
    "blocks on top of it and if the block is not picked up.\n"
    "I can only unstack a block from on top of another block if the block I am unstacking was really on top of the other block.\n"
    "I can only unstack a block from on top of another block if the block I am unstacking is clear.\n"
    "Once I pick up or unstack a block, I am holding the block.\nI can only put down a block that I am holding.\n"
    "I can only stack a block on top of another block if I am holding the block being stacked.\n"
    "I can only stack a block on top of another block if the block onto which I am stacking the block is clear.\n"
    "Once I put down or stack a block, my hand becomes empty.\n"
    'If a state is defined by a list of following predicates "clear block", "on-table block", "arm-empty", "holding block", '
    'and "on block1 block2", how are successor states defined? Provide only the python code that returns a list of successor '
    "states for a state.\n"
    # --- our single addition (format only, no hints about the logic): ---
    'Represent a state as a Python set of strings, for example {"clear a", "on-table a", "on b a", "arm-empty"}, '
    "and return each successor as a new set of strings.")

TOS_GOAL_PROMPT = ("Provide only the python code that tests whether a state is a goal state. "
                   "Assume that the goal configuration is provided in the same format. "
                   "The function must be called is_goal_state(state, goal_state).")

def tos_extract_python(text):
    blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    return "\n\n".join(blocks) if blocks else text

def tos_load_functions(succ_code, goal_code):
    ns = {}
    exec(succ_code, ns)
    succ_name = next((n for n in re.findall(r"^def (\w+)\(", succ_code, re.M) if "succ" in n.lower()),
                     re.findall(r"^def (\w+)\(", succ_code, re.M)[0])
    succ_fn = ns[succ_name]
    ns2 = {}
    exec(goal_code, ns2)
    goal_name = next((n for n in re.findall(r"^def (\w+)\(", goal_code, re.M) if "goal" in n.lower()),
                     re.findall(r"^def (\w+)\(", goal_code, re.M)[0])
    return succ_fn, ns2[goal_name]


# ==== glue ====
_saved_subset = json.loads((ROOT / "results/blocksworld/shared_subset.json").read_text())   # read only
assert _saved_subset == _subset, "problem order differs from the saved shared_subset.json"


def fresh_variant(succ_code, goal_code):
    """The same two lines tos_fresh_run (cell 52) uses to build the search variant."""
    succ_fn, goal_fn = tos_load_functions(succ_code, goal_code)
    variant = bw_make_tos_variant(succ_fn, goal_fn, _str_set, bw_strings_to_atoms, _str_set)
    return variant
