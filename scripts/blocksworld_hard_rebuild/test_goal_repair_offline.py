"""Offline tests for the goal-test repair (no model calls; a fake client stands in for Azure).

    python -m unittest scripts.blocksworld_hard_rebuild.test_goal_repair_offline -v
"""
from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

from . import goal_repair_generate as gen
from . import goal_tests as gt
from . import nbcode as nb

HERE = Path(__file__).resolve().parent
NOTEBOOK = gen.ROOT / "notebooks/04_haleema_blocksworld_hard100.ipynb"
OUT = gen.OUT


def dump(node):
    return ast.dump(node, include_attributes=False)


def cell_tree(i):
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    src = "".join(cells[i]["source"])
    return ast.parse("\n".join(l for l in src.splitlines() if not l.startswith("%%")))


def copied_sections():
    """(cell, statement) for every statement under a '# ==== notebook 04 cell N (verbatim) ====' header."""
    src = (HERE / "goal_repair_generate.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    lines = src.splitlines()
    headers = [(i + 1, int(m.group(1)) if m.group(1) else None) for i, l in enumerate(lines)
               for m in [re.match(r"# ==== (?:notebook 04 cell (\d+) \(verbatim\)|glue)", l)] if m]
    out = []
    for n in tree.body:
        before = [c for ln, c in headers if ln < n.lineno]
        if before and before[-1] is not None:
            out.append((before[-1], n))
    return out


class FakeResponse:
    def __init__(self, text, model=gen.EXPECTED_MODEL):
        msg = type("M", (), {"content": text})()
        self.choices = [type("C", (), {"message": msg, "finish_reason": "stop"})()]
        self.model, self.id = model, "fake"
        self.usage = type("U", (), {"model_dump": lambda self, mode=None: {
            "prompt_tokens": 10, "completion_tokens": 5, "completion_tokens_details": {"reasoning_tokens": 2}}})()


class FakeClient:
    def __init__(self, text="```python\ndef is_goal_state(state, goal_state):\n    return goal_state <= state\n```", model=gen.EXPECTED_MODEL):
        self.sent, self.text, self.model = [], text, model
        self.chat = type("Chat", (), {})()
        self.chat.completions = type("Comp", (), {"create": self.create})()

    def with_options(self, **kw):
        self.options = kw
        return self

    def create(self, **kw):
        self.sent.append(copy.deepcopy(kw))
        return FakeResponse(self.text, self.model)


class CopiedCode(unittest.TestCase):
    def test_copied_statements_equal_the_notebook_cells(self):
        sections = copied_sections()
        self.assertEqual(len(sections), 9)
        for cell, node in sections:
            self.assertIn(dump(node), {dump(n) for n in cell_tree(cell).body}, f"statement at line {node.lineno} is not in cell {cell}")

    def test_only_this_module_names_a_client(self):
        for name in ("goal_tests.py", "goal_repair.py", "nbcode.py", "worker.py", "rebuild.py"):
            if not (HERE / name).exists():
                continue
            src = (HERE / name).read_text(encoding="utf-8")
            for word in ("AzureOpenAI", "get_client"):
                self.assertNotIn(word, src, f"{word} in {name}")
            imported = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
            imported |= {n.module or "" for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom)}
            self.assertFalse({"goal_repair_generate", "openai"} & imported, f"{name} imports the paid module or openai")

    def test_request_sends_only_model_messages_and_token_cap(self):
        gen.config = {"AZURE_OPENAI_DEPLOYMENT": gen.EXPECTED_DEPLOYMENT}
        request, extra = gen._request([{"role": "user", "content": "x"}], 1, gen.METHOD_LLM["tos"])
        self.assertEqual(extra, {})
        self.assertEqual(request["max_completion_tokens"], 16384)
        self.assertEqual(gen.GOAL_REQUEST, 'Represent a state as a Python set of strings, for example {"clear a", "on-table a", '
                         '"on b a", "arm-empty"}. ' + gen.TOS_GOAL_PROMPT)


class Budget(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [mock.patch.object(gen, "OUT", Path(self.tmp.name)),
                        mock.patch.object(gen, "CALLS_LOG", Path(self.tmp.name) / "calls_log.jsonl")]
        for p in self.patches:
            p.start()
        gen.config = {"AZURE_OPENAI_DEPLOYMENT": gen.EXPECTED_DEPLOYMENT, "AZURE_OPENAI_API_VERSION": "test"}
        self.client = FakeClient()
        gen.llm_client = self.client

    def tearDown(self):
        gen.llm_client = None
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_call_is_logged_before_and_after(self):
        rec = gen.paid_call([{"role": "user", "content": "x"}], 1, 1)
        events = [e["event"] for e in gen.logged()]
        self.assertEqual(events, ["request", "response"])
        self.assertEqual(rec["call"], 1)
        self.assertEqual(self.client.options, {"timeout": 300, "max_retries": 0})
        self.assertEqual(self.client.sent[0], {"model": gen.EXPECTED_DEPLOYMENT, "messages": [{"role": "user", "content": "x"}],
                                               "max_completion_tokens": 16384})

    def test_eleventh_request_is_refused_before_sending(self):
        for i in range(gen.MAX_CALLS):
            gen.log({"event": "request", "call": i + 1, "attempt": 9})
        with self.assertRaises(gen.BudgetExceeded):
            gen.paid_call([{"role": "user", "content": "x"}], 1, 1)
        self.assertEqual(self.client.sent, [])
        self.assertEqual(gen.requests_sent(), gen.MAX_CALLS)

    def test_errors_count_and_are_not_retried(self):
        def boom(**kw):
            self.client.sent.append(kw)
            raise TimeoutError("fake")
        self.client.chat.completions.create = boom
        with self.assertRaises(gen.StopRun):
            gen.paid_call([{"role": "user", "content": "x"}], 1, 1)
        self.assertEqual(len(self.client.sent), 1)
        self.assertEqual([e["event"] for e in gen.logged()], ["request", "error"])

    def test_other_model_stops_the_run(self):
        gen.llm_client = FakeClient(model="other-model")
        with self.assertRaises(gen.StopRun):
            gen.paid_call([{"role": "user", "content": "x"}], 1, 1)

    def test_full_repair_with_fake_client_changes_only_the_goal(self):
        r = gen.repair(1)
        self.assertEqual((r["rounds"], r["calls"], r["goal_tests_pass"]), (1, 1, True))
        self.assertEqual(r["unchanged_from_recovered"], {"successor": True, "heuristic": True})
        self.assertEqual(len(self.client.sent), 1)
        self.assertTrue(self.client.sent[0]["messages"][-1]["content"].startswith("FEEDBACK: is_goal_state(state, goal_state) returned False"))


class GoalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = gt.build_cases()

    def test_cases_are_deterministic_and_cover_all_sizes(self):
        self.assertEqual(len(self.cases["accept"]), 20)
        self.assertEqual(len(self.cases["initial"]), 100)
        self.assertEqual({nb.BLOCKS[pid] for pid, _, _ in self.cases["accept"]} >= {4, 20}, True)
        self.assertTrue(all(w for _, _, w in self.cases["accept"]))
        self.assertFalse(any(w for _, _, w in self.cases["reject"]))

    def test_recovered_goal_functions(self):
        got = {k: gt.run_goal_tests(gt.recovered_goal(k), self.cases)["ok"] for k in range(1, 6)}
        self.assertEqual(got, {1: False, 2: True, 3: True, 4: True, 5: False})

    def test_subset_reference_passes_and_always_true_fails(self):
        self.assertTrue(gt.run_goal_tests("def is_goal_state(state, goal_state):\n    return goal_state <= state\n", self.cases)["ok"])
        bad = gt.run_goal_tests("def is_goal_state(state, goal_state):\n    return True\n", self.cases)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["groups"]["reject"]["failed"], 20)


class SavedRepair(unittest.TestCase):
    """Checks on the saved paid run (skipped until it exists)."""

    def setUp(self):
        if not (OUT / "attempt_01" / "result.json").exists():
            self.skipTest("goal repair not run yet")

    def test_budget_and_log(self):
        log = [json.loads(l) for l in (OUT / "calls_log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        req = [e for e in log if e["event"] == "request"]
        self.assertLessEqual(len(req), gen.MAX_CALLS)
        for e in req:
            self.assertTrue(any(x["event"] in ("response", "error") and x["call"] == e["call"] for x in log))
            self.assertEqual(e["request"]["deployment"], gen.EXPECTED_DEPLOYMENT)
        for e in log:
            if e["event"] == "response":
                self.assertEqual(e["model"], gen.EXPECTED_MODEL)

    def test_only_goal_changed_and_it_passes(self):
        for k in gen.ATTEMPTS:
            folder = OUT / f"attempt_{k:02d}"
            rec = gen.recovered(k)
            for part in ("successor", "heuristic"):
                self.assertEqual((folder / f"{part}.py").read_bytes(), rec[part].encode("utf-8"))
            self.assertTrue(gt.run_goal_tests((folder / "goal.py").read_text(encoding="utf-8"))["ok"])


if __name__ == "__main__":
    unittest.main()
