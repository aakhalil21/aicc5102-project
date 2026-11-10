"""Generated-source integrity, isolated loading, and controlled semantics."""
from __future__ import annotations

import ast
from collections import Counter
import hashlib
import json
from pathlib import Path

from scripts.crossword_tos_paper import runner as prior_safety
from .core import from_rows, reference_successors, reference_goal, normalize_transitions


def hash_bytes(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()


def inspect_source(source:str,component:str):
    tree=prior_safety._safe_source_tree(source)
    funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef)]
    preferred="successors" if component=="successor" else "is_goal"
    matches=[n for n in funcs if n.name==preferred]
    if len(matches)!=1:
        raise ValueError(f"Expected unique {preferred} function; found {[n.name for n in funcs]}")
    f=matches[0]
    args=f.args
    if args.vararg or args.kwarg or args.kwonlyargs or args.posonlyargs or args.defaults:
        raise ValueError(f"{preferred} has unsupported signature")
    expected=["state","walls","targets","width","height"] if component=="successor" else ["state","targets"]
    names=[x.arg for x in args.args]
    if names!=expected:raise ValueError(f"{preferred} signature {names}, expected {expected}")
    return {"entrypoint":preferred,"signature":names,"sha256":hash_bytes(source.encode()),
            "functions":[n.name for n in funcs],"source_safe":True}


def load_pair(successor_source:str,goal_source:str):
    inspect_source(successor_source,"successor");inspect_source(goal_source,"goal")
    namespace={}
    exec(compile(successor_source,"<generated-successor>","exec"),namespace)
    exec(compile(goal_source,"<generated-goal>","exec"),namespace)
    return namespace["successors"],namespace["is_goal"]


FIXTURES={
 "open_push":["######","#    #","# @$.#","#    #","######"],
 "blocked_wall":["#####","#@$##","# . #","#####"],
 "blocked_box":["######","#@$$##","# .. #","######"],
 "on_target":["#####","#   #","# @*#","#   #","#####"],
 "deadlock_corner":["#####","##$ #","#@  #","# . #","#####"],
 "boundary":["@ $."],
}


def semantic_check(successors,goal):
    results={};defects=[]
    for name,rows in FIXTURES.items():
        board=from_rows(rows);state=board.initial
        before=(state,board.walls,board.targets)
        expected=reference_successors(state,board.walls,board.targets,board.width,board.height)
        try:
            raw=successors(state,board.walls,board.targets,board.width,board.height)
            observed=normalize_transitions(raw,board,state)
            goal_value=goal(state,board.targets)
            if type(goal_value) is not bool:raise TypeError("Goal must return bool")
            reference_value=reference_goal(state,board.targets)
            item={"expected":repr(expected),"observed":repr(observed),
                  "successor_multiset_matches":Counter(map(repr,expected))==Counter(map(repr,observed)),
                  "ordering_matches":expected==observed,
                  "duplicate_successors":len(observed)!=len(set(map(repr,observed))),
                  "goal_matches":goal_value==reference_value,
                  "input_unchanged":before==(state,board.walls,board.targets)}
            for field in ("successor_multiset_matches","ordering_matches","goal_matches","input_unchanged"):
                if not item[field]:defects.append(f"{name}:{field}")
            if item["duplicate_successors"]:defects.append(f"{name}:duplicate_successors")
            results[name]=item
        except Exception as exc:
            results[name]={"error_type":type(exc).__name__,"error":str(exc)}
            defects.append(f"{name}:component_error")
    # A completed target board must be accepted; an incomplete one rejected.
    board=from_rows(FIXTURES["on_target"])
    completed=(board.initial[0],tuple(sorted(board.targets)))
    try:
        if goal(completed,board.targets) is not True:defects.append("completed_goal_rejected")
    except Exception as exc:defects.append(f"completed_goal_error:{type(exc).__name__}")
    return {"status":"PASS" if not defects else "FAILED","defects":defects,"fixtures":results,
            "scope":"Controlled checks; not a proof over all states"}
