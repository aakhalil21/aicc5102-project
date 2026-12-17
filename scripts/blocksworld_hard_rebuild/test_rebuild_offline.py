"""Offline tests for the hard BlocksWorld rebuild. No model or API calls.

    python -m unittest scripts.blocksworld_hard_rebuild.test_rebuild_offline -v
"""
from __future__ import annotations

import ast
import csv
import hashlib
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from . import guard
from . import nbcode as nb
from . import rebuild

HERE = Path(__file__).resolve().parent
NOTEBOOK = rebuild.NOTEBOOK
MARKER = re.compile(r"^# ==== (?:notebook 04 cell (\d+)|(rebuild glue))")
GLUE_NAMES = {"ROOT", "BW_RESULTS", "USE_MOCK", "paper_run", "ours_setup", "ours_run"}


def cell_tree(index):
    cell = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"][index]
    src = "\n".join(l for l in "".join(cell["source"]).split("\n") if not l.startswith("%%"))
    return ast.parse(src)


def dump(node):
    return ast.dump(node, include_attributes=False)


def nbcode_sections():
    """(section, node) for every top-level statement of nbcode.py; section = cell number or 'glue'."""
    src = (HERE / "nbcode.py").read_text(encoding="utf-8")
    markers = []
    for lineno, line in enumerate(src.split("\n"), 1):
        m = MARKER.match(line)
        if m:
            markers.append((lineno, int(m.group(1)) if m.group(1) else "glue"))
    out = []
    for node in ast.parse(src).body:
        before = [s for ln, s in markers if ln < node.lineno]
        out.append((before[-1] if before else "header", node))
    return out


def name_of(node):
    if hasattr(node, "name"):
        return node.name
    if isinstance(node, ast.Assign):
        return ", ".join(ast.unparse(t) for t in node.targets)
    return ast.unparse(node).split("\n")[0]


def function(tree, name):
    return next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)


class CellIdentity(unittest.TestCase):
    def test_every_copied_statement_is_identical_to_its_cell(self):
        checked = 0
        cache = {}
        for section, node in nbcode_sections():
            if section in ("header", "glue"):
                continue
            tree = cache.setdefault(section, cell_tree(section))
            self.assertIn(dump(node), {dump(n) for n in tree.body},
                          f"nbcode.py statement {name_of(node)!r} is not identical to any statement in notebook cell {section}")
            checked += 1
        self.assertEqual(checked, 78)   # every statement outside the glue sections

    def test_required_functions_are_copied_from_the_named_cells(self):
        where = {name_of(n): s for s, n in nbcode_sections()}
        required = {6: ["bw_parse_problem", "bw_check_parsed"], 10: ["bw_apply", "bw_validate_plan", "ARITY"],
                    12: ["bw_bfs", "bw_best_first", "bw_gbfs", "_backtrack"], 14: ["BW_SUBSET", "BW_PILOT"],
                    30: ["successor_states_run1", "is_goal_state_run1", "generate_successor_states_run2", "is_goal_state_run2",
                         "get_successor_states_run3", "is_goal_state_run3", "successor_states_run4", "is_goal_state_run4",
                         "successor_states_run5", "is_goal_state_run5"],
                    32: ["bw_make_tos_variant", "bw_infer_action", "bw_atoms_to_strings", "bw_strings_to_atoms", "TOS_VARIANTS", "_str_set"],
                    36: ["run_tos", "h_goal_count", "TOS_LIMITS"], 40: ["tos_load_functions", "_load_fn", "tos_heuristic_test"]}
        for cell, names in required.items():
            for name in names:
                self.assertEqual(where.get(name), cell, f"{name} should come from cell {cell}")

    def test_glue_is_limited_and_no_model_client_is_copied(self):
        glue = {name_of(n) for s, n in nbcode_sections() if s == "glue"}
        self.assertEqual(glue, GLUE_NAMES)
        src = (HERE / "nbcode.py").read_text(encoding="utf-8")
        for word in ("get_client", "llm_chat", "call_llm", "LLMMeter", "AzureOpenAI", "openai", "tos_generate", "bw_log_settings"):
            self.assertNotIn(word, src)

    def test_glue_calls_run_tos_exactly_as_the_notebook(self):
        glue = {n.name: n for s, n in nbcode_sections() if s == "glue" and isinstance(n, ast.FunctionDef)}
        returns = lambda f: [dump(r.value) for r in sorted((r for r in ast.walk(f) if isinstance(r, ast.Return)), key=lambda r: r.lineno)]
        # Published pairs: cell 67 (RUN CELL 3) and cell 38.
        loop67 = next(n for n in cell_tree(67).body if isinstance(n, ast.For))
        calls67 = [dump(s.value) for s in loop67.body]
        loop38 = next(n for n in cell_tree(38).body if isinstance(n, ast.For))
        calls38 = [dump(s.value) for s in loop38.body]
        self.assertEqual(returns(glue["paper_run"]), calls67)
        self.assertEqual(calls67, calls38)
        # Model-written attempts: tos_ours_run in cell 40.
        ours = function(cell_tree(40), "tos_ours_run")
        start = next(i for i, s in enumerate(ours.body) if isinstance(s, ast.Assign) and ast.unparse(s.targets[0]) == "(succ_fn, goal_fn)")
        self.assertEqual([dump(s) for s in glue["ours_setup"].body[1:6]], [dump(s) for s in ours.body[start:start + 5]])
        run_calls = [dump(s.value) for s in ours.body if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                     and getattr(s.value.func, "id", "") == "run_tos"]
        self.assertEqual(returns(glue["ours_run"]), run_calls)


class SampleAndSearch(unittest.TestCase):
    def test_sample_reproduces_saved_ids_and_pilot(self):
        derived = json.loads((rebuild.DERIVED / "sample_100.json").read_text(encoding="utf-8"))
        self.assertEqual(nb.BW_SUBSET, derived["ids"])
        self.assertEqual(nb.BW_PILOT, rebuild.PILOT)
        self.assertEqual(len(nb.BW_SUBSET), 100)
        saved = rebuild.OUT / "sample_100.json"
        if saved.exists():
            self.assertEqual(json.loads(saved.read_text(encoding="utf-8"))["ids"], derived["ids"])

    def test_recovered_code_matches_derived_manifest(self):
        rebuild.recovered_checks()   # raises on any change

    def test_tiny_search_on_two_small_problems(self):
        for pid in ("instance-1", "instance-6"):
            p = nb.ALL_BY_ID[pid]
            oracle = nb.bw_bfs(p, nb.oracle_successors, nb.goal_subset)
            self.assertEqual(oracle["status"], "GOAL_FOUND")
            if pid == "instance-1":
                self.assertEqual(len(oracle["plan"]), 10)       # cell 12 saved output: "BFS on instance-1 -> 10 actions"
            for name, (succ, goal) in nb.TOS_VARIANTS.items():
                r = nb.bw_bfs(p, succ, goal, **nb.TOS_LIMITS["bfs"])
                self.assertTrue(nb.bw_validate_plan(p, r["plan"])["valid"], (pid, name))
                self.assertEqual(len(r["plan"]), len(oracle["plan"]), (pid, name))   # BFS is optimal
                g = nb.bw_gbfs(p, succ, goal, nb.h_goal_count, **nb.TOS_LIMITS["gbfs"])
                self.assertTrue(nb.bw_validate_plan(p, g["plan"])["valid"], (pid, name))
            codes = {}
            for k in (1, 2):
                folder = rebuild.RECOVERED / f"attempt_{k:02d}"
                codes[k] = {key: (folder / f"{part}.py").read_text(encoding="utf-8") for part, key in
                            (("successor", "succ_code"), ("goal", "goal_code"), ("heuristic", "h_code"))}
            _, (succ, goal), h = nb.ours_setup(codes[2], 2)
            r = nb.bw_bfs(p, succ, goal, **nb.TOS_LIMITS["bfs"])
            self.assertEqual(len(r["plan"]), len(oracle["plan"]))
            self.assertTrue(nb.bw_validate_plan(p, nb.bw_gbfs(p, succ, goal, h, **nb.TOS_LIMITS["gbfs"])["plan"])["valid"])
            _, (succ, goal), _ = nb.ours_setup(codes[1], 1)
            r = nb.bw_bfs(p, succ, goal, **nb.TOS_LIMITS["bfs"])
            self.assertEqual((r["status"], r["expanded"]), ("SEARCH_EXHAUSTED", 125))   # all 125 states, goal never true

    def test_network_guard(self):
        guard.install()
        import socket
        with self.assertRaises(guard.NetworkBlocked):
            __import__("openai")
        with self.assertRaises(guard.NetworkBlocked):
            socket.getaddrinfo("example.com", 443)
        with socket.socket() as s, self.assertRaises(guard.NetworkBlocked):
            s.connect(("203.0.113.1", 443))     # TEST-NET-3 literal: no DNS lookup


@unittest.skipUnless(rebuild.MANIFEST.exists() and (rebuild.RUNS / f"main_seed{rebuild.MAIN_SEED}").exists(), "rebuild not run yet")
class SavedRebuild(unittest.TestCase):
    def test_manifest_matches_current_inputs(self):
        rebuild.prepare()

    def test_main_pass_complete_and_plans_validate(self):
        config = rebuild.prepare()
        h = rebuild.sha_bytes(rebuild.canonical(config))
        for c in rebuild.CONDITIONS:
            records = rebuild.prior(rebuild.RUNS / f"main_seed{rebuild.MAIN_SEED}" / f"{c['condition']}.jsonl")
            self.assertEqual(len(records), 100, c["condition"])
            self.assertEqual([r["problem_id"] for r in records], nb.BW_SUBSET)
            self.assertTrue(all(r["manifest_sha256"] == h for r in records))
        rebuild.validate()   # raises if any saved plan disagrees with the cell 10 validator

    def test_resume_reuses_every_saved_condition(self):
        with patch.object(rebuild, "run_worker", side_effect=AssertionError("search rerun")):
            rebuild.evaluate(("main",))

    def test_summary_matches_records(self):
        if not (rebuild.OUT / "summary.csv").exists():
            self.skipTest("summary not written yet")
        with (rebuild.OUT / "summary.csv").open(newline="", encoding="utf-8") as f:
            rows = {r["condition"]: r for r in csv.DictReader(f)}
        for c in rebuild.CONDITIONS:
            records = rebuild.prior(rebuild.RUNS / f"main_seed{rebuild.MAIN_SEED}" / f"{c['condition']}.jsonl")
            self.assertEqual(int(rows[c["condition"]]["seed0"]), sum(r["valid"] for r in records))
            self.assertEqual(int(rows[c["condition"]]["paper"]), rebuild.PAPER[c["condition"]])


if __name__ == "__main__":
    unittest.main()
