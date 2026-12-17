"""Code copied VERBATIM from notebooks/04_haleema_blocksworld_hard100.ipynb, for the offline rebuild of the hard-set
ToS results. Nothing here calls a model: cells that create or use a model client are not copied.

Each "# ==== notebook 04 cell N" section holds top-level statements copied unchanged from that cell (file-writing
lines and print-only lines are left out). test_rebuild_offline.py proves every statement in those sections is
identical (ast.dump) to a statement in the named cell. The "# ==== rebuild glue" sections are NOT from the notebook:
they set the paths the notebook took from its working folder, and call run_tos with exactly the arguments the notebook
used (also checked by the test).
"""
# ==== notebook 04 cell 4: data folder and problem list ====
from pathlib import Path

import re, json, csv, hashlib, random, math, statistics, threading, time, types, copy, heapq

from collections import deque, Counter

from time import perf_counter


# ==== rebuild glue (not in the notebook): the notebook finds ROOT from its working folder ====
ROOT = Path(__file__).resolve().parents[2]
BW_RESULTS = None      # set by the worker to a fresh folder; run_tos writes its CSV through _out_dir()
USE_MOCK = False       # _out_dir() reads it; the rebuild never uses the notebook's mock model


# ==== notebook 04 cell 4 (continued): data folder and problem list ====
def _find_hard_data(root):
    """The new dataset must be in data/blocksworld_hard/. 2026-11-21: no search in other folders (the old rglob
    fallback found a wrong copy in data/data/blocksworld/), so the wrong folder can never be used by accident."""
    d = root / "data" / "blocksworld_hard"
    missing = [n for n in ("prompts.json", "domain_bw.pddl", "ground_truth") if not (d / n).exists()]
    if missing:
        raise FileNotFoundError(f"The hard BlocksWorld dataset must be in {d} (missing: {missing}). Copy the contents "
                                "of Archive.zip there (without __MACOSX/), then run scripts/verify_datasets.py.")
    return d

BW_DATA = _find_hard_data(ROOT)

BW_INSTANCES = sorted((BW_DATA / "ground_truth").glob("instance-*.pddl"), key=lambda p: int(p.stem.split("-")[-1]))



# ==== notebook 04 cell 6: problem parser ====
def bw_parse_problem(path):
    text = path.read_text().lower()
    objects = re.search(r"\(:objects\s+(.*?)\)", text, re.S).group(1).split()
    init_block = re.search(r"\(:init(.*?)\)\s*\(:goal", text, re.S).group(1)
    goal_block = re.search(r"\(:goal\s*\(and(.*)\)\s*\)\s*\)", text, re.S).group(1)
    def atoms(block):
        found = re.findall(r"\(([a-z\-]+)((?:\s+[a-z0-9_\-]+)*)\s*\)", block)
        return frozenset((pred, *args.split()) for pred, args in found)
    return {"id": path.stem, "objects": tuple(objects), "init": atoms(init_block), "goal": atoms(goal_block)}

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

ALL_PROBLEMS = [bw_parse_problem(p) for p in BW_INSTANCES]

for p in ALL_PROBLEMS:
    bw_check_parsed(p)

ALL_BY_ID = {p["id"]: p for p in ALL_PROBLEMS}



# ==== notebook 04 cell 10: action rules and plan validator ====
def bw_apply(state, action):
    """Apply one action using the rules of domain_bw.pddl. Returns (new_state, None) or (None, reason)."""
    name, *args = action
    s = set(state)
    if name == "pick-up":
        (x,) = args
        if not {("clear", x), ("ontable", x), ("handempty",)} <= s: return None, f"pick-up {x}: precondition failed"
        s -= {("clear", x), ("ontable", x), ("handempty",)}; s |= {("holding", x)}
    elif name == "put-down":
        (x,) = args
        if ("holding", x) not in s: return None, f"put-down {x}: not holding"
        s -= {("holding", x)}; s |= {("clear", x), ("handempty",), ("ontable", x)}
    elif name == "stack":
        x, y = args
        if not {("clear", y), ("holding", x)} <= s: return None, f"stack {x} {y}: precondition failed"
        s -= {("clear", y), ("holding", x)}; s |= {("handempty",), ("clear", x), ("on", x, y)}
    elif name == "unstack":
        x, y = args
        if not {("on", x, y), ("clear", x), ("handempty",)} <= s: return None, f"unstack {x} {y}: precondition failed"
        s -= {("on", x, y), ("clear", x), ("handempty",)}; s |= {("holding", x), ("clear", y)}
    else:
        return None, f"unknown action {name}"
    return frozenset(s), None

ARITY = {"pick-up": 1, "put-down": 1, "stack": 2, "unstack": 2}

def bw_validate_plan(problem, plan):
    out = {"valid": False, "failed_step": None, "reason": None, "plan_length": None}
    if plan is None:
        out["reason"] = "no plan"; return out
    out["plan_length"] = len(plan)
    state = problem["init"]
    for i, action in enumerate(plan, 1):
        action = tuple(action)
        if not action or action[0] not in ARITY or len(action) != ARITY[action[0]] + 1:
            out.update(failed_step=i, reason=f"malformed action {action}"); return out
        if any(a not in problem["objects"] for a in action[1:]):
            out.update(failed_step=i, reason="unknown object"); return out
        state, reason = bw_apply(state, action)
        if state is None:
            out.update(failed_step=i, reason=reason); return out
    ok = problem["goal"] <= state
    out.update(valid=ok, reason=None if ok else "goal not satisfied")
    return out

tiny = {"id": "tiny", "objects": ("a", "b"),
        "init": frozenset({("ontable", "a"), ("ontable", "b"), ("clear", "a"), ("clear", "b"), ("handempty",)}),
        "goal": frozenset({("on", "a", "b")})}

good = [("pick-up", "a"), ("stack", "a", "b")]

assert bw_validate_plan(tiny, good)["valid"]

assert not bw_validate_plan(tiny, good[:1])["valid"]

assert not bw_validate_plan(tiny, [("stack", "a", "b")])["valid"]

assert not bw_validate_plan(tiny, [("pick-up", "a"), ("pick-up", "b")])["valid"]



# ==== notebook 04 cell 12: BFS and GBFS ====
def bw_bfs(problem, successors, is_goal, max_states=500_000, max_seconds=60):
    """successors(problem, state) -> list of (action, next_state). State = frozenset of atoms."""
    t0 = perf_counter(); start = problem["init"]
    parent = {start: None}; queue = deque([start]); expanded = generated = 0
    def finish(status, state=None):
        return {"status": status, "plan": _backtrack(parent, state) if status == "GOAL_FOUND" else None,
                "expanded": expanded, "generated": generated, "seconds": perf_counter() - t0}
    while queue:
        if perf_counter() - t0 > max_seconds: return finish("TIME_LIMIT")
        state = queue.popleft()
        if is_goal(problem, state): return finish("GOAL_FOUND", state)
        expanded += 1
        for action, nxt in successors(problem, state):
            generated += 1
            if nxt in parent: continue
            if len(parent) >= max_states: return finish("STATE_LIMIT")
            parent[nxt] = (state, action); queue.append(nxt)
    return finish("SEARCH_EXHAUSTED")

def _backtrack(parent, state):
    plan = []
    while parent[state] is not None:
        prev, action = parent[state]; plan.append(action); state = prev
    return plan[::-1]

def bw_best_first(problem, successors, is_goal, h, g_weight=0.0, max_states=500_000, max_seconds=60):
    """g_weight = 0 -> greedy best-first search (GBFS); g_weight = 1 -> A*. h(problem, state) -> number."""
    t0 = perf_counter(); start = problem["init"]
    parent, g = {start: None}, {start: 0}
    try:
        heap = [(h(problem, start), 0, 0, start)]
    except Exception as e:
        return {"status": f"HEURISTIC_ERROR {type(e).__name__}", "plan": None, "expanded": 0, "generated": 0, "seconds": 0.0}
    closed, tie, expanded, generated = set(), 1, 0, 0
    def finish(status, state=None):
        return {"status": status, "plan": _backtrack(parent, state) if status == "GOAL_FOUND" else None,
                "expanded": expanded, "generated": generated, "seconds": perf_counter() - t0}
    while heap:
        if perf_counter() - t0 > max_seconds: return finish("TIME_LIMIT")
        _, gs, _, state = heapq.heappop(heap)
        if state in closed: continue
        closed.add(state)
        if is_goal(problem, state): return finish("GOAL_FOUND", state)
        expanded += 1
        for action, nxt in successors(problem, state):
            generated += 1
            ng = gs + 1
            if nxt in g and (g_weight == 0 or g[nxt] <= ng): continue
            try:
                hv = float(h(problem, nxt))
            except Exception as e:
                return finish(f"HEURISTIC_ERROR {type(e).__name__}")
            g[nxt], parent[nxt] = ng, (state, action)
            heapq.heappush(heap, (g_weight * ng + hv, ng, tie, nxt)); tie += 1
            if len(g) >= max_states: return finish("STATE_LIMIT")
    return finish("SEARCH_EXHAUSTED")

def bw_gbfs(problem, successors, is_goal, h, **kw):  return bw_best_first(problem, successors, is_goal, h, 0.0, **kw)

def bw_astar(problem, successors, is_goal, h, **kw): return bw_best_first(problem, successors, is_goal, h, 1.0, **kw)

def goal_subset(problem, state):
    return problem["goal"] <= state

def oracle_successors(problem, state):           # TEST ORACLE ONLY (domain rules), never reported as ToS
    objs, out = problem["objects"], []
    cands = [("pick-up", o) for o in objs] + [("put-down", o) for o in objs]
    cands += [("stack", x, y) for x in objs for y in objs if x != y]
    cands += [("unstack", x, y) for x in objs for y in objs if x != y]
    for a in cands:
        nxt, _ = bw_apply(state, a)
        if nxt is not None: out.append((a, nxt))
    return out



# ==== notebook 04 cell 14: 100-problem sample (file-writing lines left out) ====
SUBSET_SEED, SAMPLE_SIZE = 2026, 100

_by_size = {}

for p in ALL_PROBLEMS:
    _by_size.setdefault(len(p["objects"]), []).append(p["id"])

_rnd = random.Random(SUBSET_SEED)

_sizes = sorted(_by_size)

_extra = set(_rnd.sample(_sizes, SAMPLE_SIZE - 5 * len(_sizes)))

BW_SUBSET = []

for k in _sizes:
    BW_SUBSET += sorted(_rnd.sample(_by_size[k], 5 + (k in _extra)), key=lambda s: int(s.split("-")[-1]))

BW_SUBSET.sort(key=lambda s: int(s.split("-")[-1]))

BW_PROBLEMS = [ALL_BY_ID[i] for i in BW_SUBSET]

BW_BY_ID = {p["id"]: p for p in BW_PROBLEMS}

BLOCKS = {p["id"]: len(p["objects"]) for p in BW_PROBLEMS}

_pilot_rnd = random.Random(SUBSET_SEED + 1)

BW_PILOT = [_pilot_rnd.choice([i for i in BW_SUBSET if BLOCKS[i] == k]) for k in range(4, 21, 2)]

assert len(BW_SUBSET) == SAMPLE_SIZE == len(set(BW_SUBSET))



# ==== notebook 04 cell 28: result-row helpers used by run_tos ====
def write_rows(path, rows):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    if not rows: return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)

def _out_dir():
    return BW_RESULTS / ("mock" if USE_MOCK else "")



# ==== notebook 04 cell 30: the paper's five published successor / goal-test pairs ====
import copy

def successor_states_run1(state):
    successors = []

    clear_blocks = state.get("clear", [])
    on_table_blocks = state.get("on-table", [])
    arm_empty = state["arm-empty"]
    holding_block = state.get("holding", None)
    on_blocks = state.get("on", [])

    if arm_empty:
        for block in clear_blocks:
            if block in on_table_blocks:
                new_state = copy.deepcopy(state)
                new_state["holding"] = block
                new_state["arm-empty"] = False
                new_state["on-table"].remove(block)
                new_state["clear"].remove(block)
                successors.append(new_state)

        for (top, bottom) in on_blocks:
            if top in clear_blocks:
                new_state = copy.deepcopy(state)
                new_state["holding"] = top
                new_state["arm-empty"] = False
                new_state["on"].remove((top, bottom))
                new_state["clear"].append(bottom)
                new_state["clear"].remove(top)
                successors.append(new_state)
    else:
        block_held = holding_block

        new_state = copy.deepcopy(state)
        new_state["on-table"].append(block_held)
        new_state["clear"].append(block_held)
        new_state["arm-empty"] = True
        new_state["holding"] = None
        successors.append(new_state)

        for block in clear_blocks:
            if block != block_held:
                new_state = copy.deepcopy(state)
                new_state["on"].append((block_held, block))
                new_state["clear"].remove(block)
                new_state["clear"].append(block_held)
                new_state["arm-empty"] = True
                new_state["holding"] = None
                successors.append(new_state)

    return successors

def is_goal_state_run1(state, goal_state):
    if "on" in goal_state:
        goal_on = set(tuple(pair) for pair in goal_state["on"])
        current_on = set(tuple(pair) for pair in state.get("on", []))
        if not goal_on.issubset(current_on):
            return False
    if "on-table" in goal_state:
        goal_on_table = set(goal_state["on-table"])
        current_on_table = set(state.get("on-table", []))
        if not goal_on_table.issubset(current_on_table):
            return False
    if "clear" in goal_state:
        goal_clear = set(goal_state["clear"])
        current_clear = set(state.get("clear", []))
        if not goal_clear.issubset(current_clear):
            return False
    return True

def generate_successor_states_run2(state):
    successors = []
    clear_blocks = {pred.split()[1] for pred in state if pred.startswith("clear")}
    on_table_blocks = {pred.split()[1] for pred in state if pred.startswith("on-table")}
    holding_block = next((pred.split()[1] for pred in state if pred.startswith("holding")), None)
    arm_empty = "arm-empty" in state
    on_top = {(pred.split()[1], pred.split()[2]) for pred in state
              if pred.startswith("on ") and len(pred.split()) == 3}   # line cut off in the PDF; restored

    if arm_empty:
        for block in clear_blocks & on_table_blocks:
            new_state = state[:]
            new_state.remove(f"clear {block}")
            new_state.remove(f"on-table {block}")
            new_state.remove("arm-empty")
            new_state.append(f"holding {block}")
            successors.append(new_state)

    if arm_empty:
        for top, bottom in on_top:
            if top in clear_blocks:
                new_state = state[:]
                new_state.remove(f"clear {top}")
                new_state.remove(f"on {top} {bottom}")
                new_state.remove("arm-empty")
                new_state.append(f"holding {top}")
                new_state.append(f"clear {bottom}")
                successors.append(new_state)

    if holding_block:
        new_state = state[:]
        new_state.remove(f"holding {holding_block}")
        new_state.append(f"on-table {holding_block}")
        new_state.append(f"clear {holding_block}")
        new_state.append("arm-empty")
        successors.append(new_state)

    if holding_block:
        for block in clear_blocks:
            if block != holding_block:
                new_state = state[:]
                new_state.remove(f"holding {holding_block}")
                new_state.remove(f"clear {block}")
                new_state.append(f"on {holding_block} {block}")
                new_state.append(f"clear {holding_block}")
                new_state.append("arm-empty")
                successors.append(new_state)

    return successors

def is_goal_state_run2(current_state, goal_state):
    current_state_set = set(current_state)
    goal_state_set = set(goal_state)
    return goal_state_set <= current_state_set

def get_successor_states_run3(state):
    successor_states = []
    arm_empty = 'arm-empty' in state
    held_block = None
    on_table_blocks = set()
    clear_blocks = set()
    stack_relations = {}

    for predicate in state:
        if predicate.startswith('on-table'):
            _, block = predicate.split()
            on_table_blocks.add(block)
        elif predicate.startswith('clear'):
            _, block = predicate.split()
            clear_blocks.add(block)
        elif predicate.startswith('holding'):
            _, block = predicate.split()
            held_block = block
        elif predicate.startswith('on'):
            _, top, bottom = predicate.split()
            stack_relations[top] = bottom

    if arm_empty:
        for block in clear_blocks.intersection(on_table_blocks):
            new_state = state.copy()
            new_state.remove('arm-empty')
            new_state.remove(f'clear {block}')
            new_state.remove(f'on-table {block}')
            new_state.add(f'holding {block}')
            successor_states.append(new_state)

        for top, bottom in stack_relations.items():
            if top in clear_blocks:
                new_state = state.copy()
                new_state.remove('arm-empty')
                new_state.remove(f'clear {top}')
                new_state.remove(f'on {top} {bottom}')
                new_state.add(f'holding {top}')
                new_state.add(f'clear {bottom}')
                successor_states.append(new_state)

    elif held_block:
        new_state = state.copy()
        new_state.add('arm-empty')
        new_state.add(f'clear {held_block}')
        new_state.add(f'on-table {held_block}')
        new_state.remove(f'holding {held_block}')
        successor_states.append(new_state)

        for block in clear_blocks:
            if block != held_block:
                new_state = state.copy()
                new_state.add('arm-empty')
                new_state.add(f'on {held_block} {block}')
                new_state.add(f'clear {held_block}')
                new_state.remove(f'clear {block}')
                new_state.remove(f'holding {held_block}')
                successor_states.append(new_state)

    return successor_states

def is_goal_state_run3(current_state, goal_state):
    return goal_state.issubset(current_state)

def successor_states_run4(state):
    successors = []

    def is_clear(block):
        return f"clear {block}" in state

    def is_on_table(block):
        return f"on-table {block}" in state

    def is_holding(block):
        return f"holding {block}" in state

    def is_arm_empty():
        return "arm-empty" in state

    def find_block_on_top(block):
        for predicate in state:
            if predicate.startswith("on ") and predicate.endswith(" " + block):
                return predicate.split()[1]
        return None

    def pick_up(block):
        if is_on_table(block) and is_clear(block) and is_arm_empty():
            new_state = state.copy()
            new_state.remove(f"on-table {block}")
            new_state.remove(f"clear {block}")
            new_state.remove("arm-empty")
            new_state.add(f"holding {block}")
            successors.append(new_state)

    def put_down(block):
        if is_holding(block):
            new_state = state.copy()
            new_state.add(f"on-table {block}")
            new_state.add(f"clear {block}")
            new_state.add("arm-empty")
            new_state.remove(f"holding {block}")
            successors.append(new_state)

    def unstack(block, below):
        if is_clear(block) and f"on {block} {below}" in state and is_arm_empty():
            new_state = state.copy()
            new_state.remove(f"on {block} {below}")
            new_state.add(f"clear {below}")
            new_state.remove("arm-empty")
            new_state.remove(f"clear {block}")
            new_state.add(f"holding {block}")
            successors.append(new_state)

    def stack(block, target):
        if is_holding(block) and is_clear(target):
            new_state = state.copy()
            new_state.add(f"on {block} {target}")
            new_state.remove(f"clear {target}")
            new_state.add(f"clear {block}")
            new_state.add("arm-empty")
            new_state.remove(f"holding {block}")
            successors.append(new_state)

    blocks = set()
    for predicate in state:
        parts = predicate.split()
        if parts[0] in ["on", "clear", "holding", "on-table"]:
            blocks.add(parts[-1])
            if parts[0] == "on":
                blocks.add(parts[1])

    for block in blocks:
        pick_up(block)
        put_down(block)
        for other_block in blocks:
            if block != other_block:
                unstack(block, other_block)
                stack(block, other_block)

    return successors

def is_goal_state_run4(current_state, goal_state):
    return goal_state <= current_state

def successor_states_run5(state):
    clear_blocks = {b.split()[1] for b in state if b.startswith("clear")}
    on_table_blocks = {b.split()[1] for b in state if b.startswith("on-table")}
    arm_empty = "arm-empty" in state
    holding_blocks = {b.split()[1] for b in state if b.startswith("holding")}
    on_top_of = {(b.split()[1], b.split()[2]) for b in state
                 if b.startswith("on ") and len(b.split()) == 3}

    successors = []

    if arm_empty:
        for block in clear_blocks.intersection(on_table_blocks):
            new_state = state.copy()
            new_state.remove("arm-empty")
            new_state.remove(f"clear {block}")
            new_state.remove(f"on-table {block}")
            new_state.add(f"holding {block}")
            successors.append(new_state)

        for (top, bottom) in on_top_of:
            if f"clear {top}" in state:
                new_state = state.copy()
                new_state.remove("arm-empty")
                new_state.remove(f"clear {top}")
                new_state.remove(f"on {top} {bottom}")
                new_state.add(f"clear {bottom}")
                new_state.add(f"holding {top}")
                successors.append(new_state)
    else:
        for block in holding_blocks:
            new_state = state.copy()
            new_state.add("arm-empty")
            new_state.add(f"clear {block}")
            new_state.add(f"on-table {block}")
            new_state.remove(f"holding {block}")
            successors.append(new_state)

        for block in holding_blocks:
            for target in clear_blocks:
                if block != target:
                    new_state = state.copy()
                    new_state.add("arm-empty")
                    new_state.remove(f"clear {target}")
                    new_state.remove(f"holding {block}")
                    new_state.add(f"on {block} {target}")
                    new_state.add(f"clear {block}")
                    successors.append(new_state)

    return successors

def is_goal_state_run5(state, goal):
    return goal.issubset(state)



# ==== notebook 04 cell 32: adapters and TOS_VARIANTS ====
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

TOS_VARIANTS = {
    "run1": bw_make_tos_variant(successor_states_run1,           is_goal_state_run1, bw_atoms_to_dict, bw_dict_to_atoms,    bw_atoms_to_dict),
    "run2": bw_make_tos_variant(generate_successor_states_run2,  is_goal_state_run2, _str_list,        bw_strings_to_atoms, _str_list),
    "run3": bw_make_tos_variant(get_successor_states_run3,       is_goal_state_run3, _str_set,         bw_strings_to_atoms, _str_set),
    "run4": bw_make_tos_variant(successor_states_run4,           is_goal_state_run4, _str_set,         bw_strings_to_atoms, _str_set),
    "run5": bw_make_tos_variant(successor_states_run5,           is_goal_state_run5, _str_set,         bw_strings_to_atoms, _str_set),
}



# ==== notebook 04 cell 34: reachable 4/5-block states (used by the cell 40 unit tests) ====
def bw_reachable(problem):
    seen, queue = {problem["init"]}, deque([problem["init"]])
    while queue:
        s = queue.popleft()
        for _, n in oracle_successors(problem, s):
            if n not in seen:
                seen.add(n); queue.append(n)
    return seen

checked_states, TEST_GOALS, space_sizes = set(), {}, {}

for p in ALL_PROBLEMS:
    if len(p["objects"]) <= 5:
        TEST_GOALS.setdefault(p["objects"], []).append(p["goal"])
        if p["objects"] not in space_sizes:
            R = bw_reachable(p)
            space_sizes[p["objects"]] = len(R)
            checked_states |= {(p["objects"], s) for s in R}



# ==== notebook 04 cell 36: run_tos, goal-count heuristic, limits ====
TOS_LIMITS = {"bfs": {"max_states": 300_000, "max_seconds": 30}, "gbfs": {"max_states": 500_000, "max_seconds": 20}}

def h_goal_count(problem, state):
    return len(problem["goal"] - state)

def run_tos(name, successors, is_goal, algo="bfs", h=None, method=None, sample=None, force=False, ids=None):
    ids = list(ids or BW_SUBSET)
    out = _out_dir() / f"tos_{name}_{algo}_results.csv"
    if out.exists() and not force:
        import pandas as _pd
        old = _pd.read_csv(out)
        if set(old.problem_id) >= set(ids):
            print(f"{name} {algo}: reusing {out.name} (valid {int(old.valid.sum())}/{len(old)}); force=True to redo")
            return old.to_dict("records")
    method = method or f"ToS {name} {algo.upper()}"
    rows, failed_all_at, t0 = {}, None, perf_counter()
    for pid in sorted(ids, key=lambda i: (BLOCKS[i], int(i.split("-")[-1]))):
        p = BW_BY_ID[pid]
        if algo == "bfs" and failed_all_at is not None and BLOCKS[pid] > failed_all_at:
            r = {"status": "SKIPPED_LARGER", "plan": None, "expanded": 0, "generated": 0, "seconds": 0.0}
        elif algo == "bfs":
            r = bw_bfs(p, successors, is_goal, **TOS_LIMITS["bfs"])
        else:
            r = bw_gbfs(p, successors, is_goal, h, **TOS_LIMITS["gbfs"])
        v = bw_validate_plan(p, r["plan"])
        rows[pid] = {"problem_id": pid, "method": method, "variant": name, "algo": algo, "sample": sample if sample is not None else name,
                     "blocks": BLOCKS[pid], "status": r["status"], "valid": v["valid"],
                     "reason": v["reason"] if r["plan"] is not None else r["status"], "plan_length": v["plan_length"],
                     "plan": json.dumps(r["plan"]), "expanded": r["expanded"], "generated": r["generated"],
                     "search_seconds": round(r["seconds"], 4), "llm_calls": 0, "input_tokens": 0, "output_tokens": 0,
                     "reasoning_tokens": 0, "llm_seconds": 0.0, "truncated": 0}
        if algo == "bfs":
            same = [rows[i] for i in rows if BLOCKS[i] == BLOCKS[pid]]
            if len(same) == sum(BLOCKS[i] == BLOCKS[pid] for i in ids) and not any(x["valid"] for x in same):
                failed_all_at = BLOCKS[pid] if failed_all_at is None else failed_all_at
    rows = [rows[i] for i in ids]
    write_rows(out, rows)
    solved = [r for r in rows if r["valid"]]
    print(f"{name} {algo}: valid {len(solved)}/{len(rows)} | largest solved: {max([r['blocks'] for r in solved], default=0)} blocks"
          f" | limit/skip {sum(r['status'] != 'GOAL_FOUND' for r in rows)} | {perf_counter() - t0:.0f}s -> {out.name}")
    return rows



# ==== notebook 04 cell 40: code loaders, successor unit test, heuristic unit test ====
def tos_extract_python(text):
    blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    return "\n\n".join(blocks) if blocks else text

def _load_fn(code, prefer):
    ns = {}
    exec(code, ns)
    names = re.findall(r"^def (\w+)\(", code, re.M)
    return ns[next((n for n in names if prefer in n.lower()), names[0])]

def tos_load_functions(succ_code, goal_code):
    return _load_fn(succ_code, "succ"), _load_fn(goal_code, "goal")

def tos_unit_test(succ_fn, max_examples=1):
    """Compare a generated successor function with the domain rules on every reachable 4/5-block state."""
    unsound = incomplete = crashed = 0
    examples = []
    for objs, s in sorted(checked_states, key=lambda t: (t[0], sorted(t[1]))):
        want = {n for _, n in oracle_successors({"objects": objs, "goal": frozenset()}, s)}
        try:
            got = {bw_strings_to_atoms(n) for n in succ_fn(set(bw_atoms_to_strings(s)))}
        except Exception as e:
            crashed += 1
            if len(examples) < max_examples: examples.append(f"state {bw_atoms_to_strings(s)} raises {type(e).__name__}: {e}")
            continue
        extra, missing = got - want, want - got
        unsound += len(extra); incomplete += len(missing)
        if (extra or missing) and len(examples) < max_examples:
            fmt = lambda S: sorted(bw_atoms_to_strings(x) for x in S)
            examples.append(f"for state {sorted(bw_atoms_to_strings(s))} your function returns {len(got)} successors but the "
                            f"rules allow {len(want)}. Wrong successors returned: {fmt(extra)}. Missing successors: {fmt(missing)}.")
    return {"unsound": unsound, "incomplete": incomplete, "crashed": crashed,
            "ok": unsound == incomplete == crashed == 0, "examples": examples}

_H_TEST = sorted(checked_states, key=lambda t: (t[0], sorted(t[1])))[::3][:300]

_H_SOLVE = [p for p in ALL_PROBLEMS if len(p["objects"]) <= 6][::15][:10]

def tos_heuristic_test(h_fn, succ_variant):
    """A heuristic cannot make plans illegal (every plan is validated), but it must run and guide the search."""
    for objs, s in _H_TEST:
        for g in TEST_GOALS[objs][:2]:
            try:
                v = h_fn(set(bw_atoms_to_strings(s)), set(bw_atoms_to_strings(g)))
                v = float(v)
            except Exception as e:
                return {"ok": False, "example": f"heuristic({sorted(bw_atoms_to_strings(s))}, {sorted(bw_atoms_to_strings(g))}) "
                                                f"raises {type(e).__name__}: {e}"}
            if not (v >= 0 and math.isfinite(v)):
                return {"ok": False, "example": f"heuristic returned {v!r}; it must return a non-negative finite number"}
    succ, goal = succ_variant
    hh = lambda p, st: h_fn(set(bw_atoms_to_strings(st)), set(bw_atoms_to_strings(p["goal"])))
    unsolved = [p["id"] for p in _H_SOLVE if bw_gbfs(p, succ, goal, hh, max_seconds=5)["plan"] is None]
    if unsolved:
        return {"ok": False, "example": f"greedy best-first search with your heuristic did not solve {len(unsolved)} of "
                                        f"{len(_H_SOLVE)} small test problems within 5 seconds"}
    return {"ok": True, "example": None}


# ==== rebuild glue (not in the notebook): run_tos calls with the notebook's exact arguments ====
def paper_run(algo, name):
    """The published pairs, as in cell 67 (RUN CELL 3) and cell 38."""
    succ, goal = TOS_VARIANTS[name]
    if algo == "bfs":
        return run_tos(name, succ, goal, "bfs", method="ToS-paper BFS")
    return run_tos(name, succ, goal, "gbfs", h=h_goal_count, method="ToS-paper GBFS (goal count)")


def ours_setup(g, attempt):
    """The lines of tos_ours_run (cell 40) after code generation: load the code, build the variant and heuristic."""
    succ_fn, goal_fn = tos_load_functions(g["succ_code"], g["goal_code"])
    h_fn = _load_fn(g["h_code"], "heur")
    variant = bw_make_tos_variant(succ_fn, goal_fn, _str_set, bw_strings_to_atoms, _str_set)
    h = lambda p, st: h_fn(set(bw_atoms_to_strings(st)), set(bw_atoms_to_strings(p["goal"])))
    name = f"ours{attempt:02d}"
    return name, variant, h


def ours_run(algo, g, attempt, ids=None):
    """The two run_tos calls of tos_ours_run (cell 40)."""
    name, variant, h = ours_setup(g, attempt)
    if algo == "bfs":
        return run_tos(name, *variant, "bfs", method="ToS-ours BFS", sample=attempt, force=True, ids=ids)
    return run_tos(name, *variant, "gbfs", h=h, method="ToS-ours GBFS (LLM heuristic)", sample=attempt, force=True, ids=ids)
