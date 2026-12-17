"""Offline tests for the 502-set goal-test repair (no model calls; a fake client stands in for Azure).

    python -m unittest scripts.blocksworld_goal_repair_502.test_repair_offline -v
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

from . import generate as gen
from . import goal_tests as gt
from . import nbcode03 as nb

HERE = Path(__file__).resolve().parent
NOTEBOOK = nb.ROOT / "notebooks/03_haleema_blocksworld_completed_v6.ipynb"
OUT = nb.ROOT / "results/blocksworld_goal_repair_502_v1"


def dump(node):
    return ast.dump(node, include_attributes=False)


def cell_dumps(i):
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    src = "\n".join(l for l in "".join(cells[i]["source"]).splitlines() if not l.startswith("%%"))
    return {dump(n) for n in ast.parse(src).body}


def sections(path):
    """(cell or None for glue, top-level statement) by the '# ==== notebook 03 cell N' / '# ==== glue' headers."""
    src = path.read_text(encoding="utf-8")
    lines = src.splitlines()
    heads = [(i + 1, int(m.group(1)) if m.group(1) else None) for i, l in enumerate(lines)
             for m in [re.match(r"# ==== (?:notebook 03 cell (\d+)|glue)", l)] if m]
    out = []
    for n in ast.parse(src).body:
        before = [c for ln, c in heads if ln < n.lineno]
        if before:
            out.append((before[-1], n))
    return out


class Verbatim(unittest.TestCase):
    def test_nbcode03_statements_equal_the_notebook(self):
        secs = sections(HERE / "nbcode03.py")
        copied = [(c, n) for c, n in secs if c is not None]
        self.assertGreater(len(copied), 30)
        for cell, node in copied:
            self.assertIn(dump(node), cell_dumps(cell), f"nbcode03.py line {node.lineno} is not in cell {cell}")
        glue = {getattr(n, "name", None) or ",".join(t.id for t in n.targets) if isinstance(n, (ast.FunctionDef, ast.Assign)) else type(n).__name__
                for c, n in secs if c is None}
        self.assertEqual(glue, {"ROOT", "BW_RESULTS", "_saved_subset", "Assert", "fresh_variant"})

    def test_required_cells_are_copied(self):
        where = {}
        for c, n in sections(HERE / "nbcode03.py"):
            if isinstance(n, (ast.FunctionDef, ast.Assign)):
                where[getattr(n, "name", None) or n.targets[0].id] = c
        for name, cell in {"bw_bfs": 37, "run_variant": 43, "bw_validate_plan": 19, "bw_apply": 19, "goal_subset": 37,
                           "bw_make_tos_variant": 41, "_str_set": 41, "tos_extract_python": 52, "tos_load_functions": 52,
                           "bw_parse_problem": 15, "BW_BY_ID": 23}.items():
            self.assertEqual(where.get(name), cell, name)

    def test_fresh_variant_is_tos_fresh_run(self):
        fn = next(n for c, n in sections(HERE / "nbcode03.py") if isinstance(n, ast.FunctionDef) and n.name == "fresh_variant")
        cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
        run = next(n for n in ast.parse("".join(cells[52]["source"])).body if isinstance(n, ast.FunctionDef) and n.name == "tos_fresh_run")
        # the same two statements; tos_fresh_run reads the code from g["succ_code"] / g["goal_code"]
        theirs = [ast.unparse(s).replace("g['succ_code']", "succ_code").replace("g['goal_code']", "goal_code") for s in run.body[-3:-1]]
        self.assertEqual([ast.unparse(s) for s in fn.body[1:3]], theirs)

    def test_generate_copied_code_equals_cells_26_and_29(self):
        secs = sections(HERE / "generate.py")
        copied = [(c, n) for c, n in secs if c is not None]
        self.assertEqual(len(copied), 5)          # read_env, ENV_FILE, LLM_SETTINGS (26); setdefault loop, _DECODING_KEYS (29)
        for cell, node in copied:
            self.assertIn(dump(node), cell_dumps(cell))
        connect = next(n for c, n in secs if isinstance(n, ast.FunctionDef) and n.name == "connect")
        body = [s for s in connect.body if not isinstance(s, (ast.Global, ast.Return))][1:]   # skip the docstring
        self.assertEqual(len(body), 7)
        for s in body:
            self.assertIn(dump(s), cell_dumps(26))

    def test_no_other_module_reaches_the_model(self):
        for name in ("nbcode03.py", "worker.py", "goal_tests.py", "repair.py"):
            src = (HERE / name).read_text(encoding="utf-8")
            self.assertNotIn("AzureOpenAI", src, name)
            imported = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
            imported |= {n.module or "" for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom)}
            self.assertFalse({"openai", "generate"} & imported, name)


class FakeClient:
    def __init__(self, text="def is_goal_state(state, goal_state):\n    return goal_state.issubset(state)", model=gen.EXPECTED_MODEL):
        self.sent, self.text, self.model, self.fail = [], text, model, None
        self.chat = type("Chat", (), {})()
        self.chat.completions = type("Comp", (), {"create": self.create})()

    def with_options(self, **kw):
        self.options = kw
        return self

    def create(self, **kw):
        self.sent.append(copy.deepcopy(kw))
        if self.fail:
            raise self.fail
        msg = type("M", (), {"content": self.text})()
        r = type("R", (), {})()
        r.choices = [type("C", (), {"message": msg, "finish_reason": "stop"})()]
        r.model, r.id = self.model, "fake"
        r.usage = type("U", (), {"model_dump": lambda self, mode=None: {
            "prompt_tokens": 100, "completion_tokens": 20, "completion_tokens_details": {"reasoning_tokens": 5}}})()
        return r


class Budget(unittest.TestCase):
    KEY, ENDPOINT = "sk-FAKE-KEY-123", "https://fake-endpoint.example.azure.com/"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = [mock.patch.object(gen, "OUT", Path(self.tmp.name)),
                  mock.patch.object(gen, "CALLS_LOG", Path(self.tmp.name) / "calls_log.jsonl")]
        for p in self.p:
            p.start()
        gen.config = {"AZURE_OPENAI_DEPLOYMENT": gen.EXPECTED_DEPLOYMENT, "AZURE_OPENAI_API_VERSION": "test",
                      "AZURE_OPENAI_API_KEY": self.KEY, "AZURE_OPENAI_ENDPOINT": self.ENDPOINT}
        self.client = gen.llm_client = FakeClient()

    def tearDown(self):
        gen.llm_client, gen.config = None, {}
        for p in self.p:
            p.stop()
        self.tmp.cleanup()

    def test_request_matches_llm_chat(self):
        gen.paid_call([{"role": "user", "content": "x"}], 1)
        self.assertEqual(self.client.options, {"timeout": 240, "max_retries": 0})
        self.assertEqual(self.client.sent, [{"model": gen.EXPECTED_DEPLOYMENT, "messages": [{"role": "user", "content": "x"}],
                                             "max_completion_tokens": 16384}])
        self.assertEqual([e["event"] for e in gen.logged()], ["request", "response"])

    def test_third_request_is_refused_before_sending(self):
        gen.paid_call([{"role": "user", "content": "x"}], 1)
        gen.paid_call([{"role": "user", "content": "x"}], 2)
        with self.assertRaises(gen.BudgetExceeded):
            gen.paid_call([{"role": "user", "content": "x"}], 3)
        self.assertEqual(len(self.client.sent), 2)

    def test_key_and_endpoint_never_reach_the_log(self):
        self.client.fail = ConnectionError(f"could not reach {self.ENDPOINT} with key {self.KEY}")
        with self.assertRaises(gen.StopRun):
            gen.paid_call([{"role": "user", "content": "x"}], 1)
        text = gen.CALLS_LOG.read_text(encoding="utf-8")
        self.assertNotIn(self.KEY, text)
        self.assertNotIn(self.ENDPOINT.rstrip("/"), text)
        self.assertEqual(len(self.client.sent), 1)          # not retried

    def test_other_model_stops(self):
        gen.llm_client = FakeClient(model="other")
        with self.assertRaises(gen.StopRun):
            gen.paid_call([{"role": "user", "content": "x"}], 1)

    def test_full_repair_continues_the_saved_conversation(self):
        r = gen.repair()
        self.assertEqual((r["rounds"], r["calls"], r["goal_tests_pass"], r["successor_unchanged"]), (1, 1, True, True))
        saved = json.loads((gen.SAVED / "conversation.json").read_text(encoding="utf-8"))["messages"]
        sent = self.client.sent[0]["messages"]
        self.assertEqual(sent[:4], saved)
        self.assertEqual(len(sent), 5)
        self.assertTrue(sent[4]["content"].startswith("FEEDBACK: is_goal_state(state, goal_state) returned False"))


class GoalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not gt.PLANS.exists():
            raise unittest.SkipTest("run `repair harness` first")
        cls.cases = gt.build_cases()

    def test_cases(self):
        self.assertGreaterEqual(len(self.cases["accept"]), 20)
        self.assertEqual(len(self.cases["reject"]), len(self.cases["accept"]))
        self.assertEqual(len(self.cases["initial"]), 502)

    def test_saved_goal_functions(self):
        self.assertEqual({k: gt.run_goal_tests(gt.saved_goal(k), self.cases)["ok"] for k in (1, 2, 3)}, {1: True, 2: False, 3: True})

    def test_always_true_fails(self):
        self.assertFalse(gt.run_goal_tests("def is_goal_state(state, goal_state):\n    return True\n", self.cases)["ok"])


class Saved(unittest.TestCase):
    def setUp(self):
        if not (OUT / "attempt_02/result.json").exists():
            self.skipTest("repair not run yet")

    def test_log_budget_and_secrets(self):
        log = [json.loads(l) for l in (OUT / "calls_log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertLessEqual(sum(e["event"] == "request" for e in log), gen.MAX_CALLS)
        env = gen.read_env(gen.ENV_FILE) if gen.ENV_FILE.is_file() else {}
        for path in OUT.rglob("*"):
            if path.is_file() and path.suffix in (".json", ".jsonl", ".csv", ".md", ".py"):
                text = path.read_text(encoding="utf-8")
                for k in ("AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"):
                    if env.get(k):
                        self.assertNotIn(env[k].rstrip("/"), text, f"{k} in {path}")
                self.assertNotIn("api-key", text.lower(), path)

    def test_only_goal_changed(self):
        self.assertEqual((OUT / "attempt_02/successor_final.py").read_bytes(), (gen.SAVED / "successor_final.py").read_bytes())
        conv = json.loads((OUT / "attempt_02/conversation.json").read_text(encoding="utf-8"))
        saved = json.loads((gen.SAVED / "conversation.json").read_text(encoding="utf-8"))["messages"]
        self.assertEqual(conv["messages"][:4], saved)
        self.assertTrue(gt.run_goal_tests((OUT / "attempt_02/goal.py").read_text(encoding="utf-8"))["ok"])


if __name__ == "__main__":
    unittest.main()
