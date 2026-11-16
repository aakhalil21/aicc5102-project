"""No-network checks for the six-cell crossword paper workflow."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import appendix_a_dfs_key_aligned as aligned
import appendix_a_dfs_published as published
import runner
from build_transcription import extract
from paper_source import paper_source_or_skip


SUCCESSOR = "def successor_states(horizontal_answers, state, vertical_answers):\n    return []"
GOAL = "def goal_test(grid, horizontal_answers, vertical_answers):\n    return True"


class OfflinePaperToS(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        results_patch = patch.object(runner, "RESULTS", Path(self.temp.name))
        results_patch.start()
        self.addCleanup(results_patch.stop)
        self.config = {"AZURE_OPENAI_DEPLOYMENT": "fake-gpt-6",
                       "AZURE_OPENAI_ENDPOINT": "https://example.invalid",
                       "AZURE_OPENAI_API_VERSION": "mock-version"}

    def raw(self, content, finish="stop"):
        body = {"id": "mock", "model": "mock-gpt-6", "choices": [{"index": 0,
                "finish_reason": finish, "message": {"role": "assistant", "content": content}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30}}
        response = MagicMock()
        response.text = json.dumps(body)
        response.headers = {"x-request-id": "mock-id"}
        return response

    def client(self, *responses):
        client = MagicMock()
        client.with_options.return_value.chat.completions.with_raw_response.create.side_effect = list(responses)
        return client

    def test_transcription_matches_paper_source(self):
        # Needs the arXiv source file; skipped (not crashed) if it is not there.
        archive = paper_source_or_skip(self)
        dfs, corrected, prompts = extract(archive)
        self.assertEqual(runner.PUBLISHED_SOURCE.read_text(encoding="utf-8"), dfs)
        self.assertEqual(runner.SEARCH_SOURCE.read_text(encoding="utf-8"), corrected)
        self.assertEqual(runner.PROMPTS, prompts)

    def test_transcription_and_published_dfs_inconsistency(self):
        state = [[None] * 5 for _ in range(5)]
        with self.assertRaises(KeyError):
            published.dfs(state, lambda _: [], lambda _: True)
        self.assertEqual(aligned.dfs(state, lambda _: [], lambda _: True)[0], [state])
        self.assertEqual(runner.PUBLISHED_SOURCE.read_text(encoding="utf-8").replace(
            "c = _str(current)", "c = str(current)", 1), runner.SEARCH_SOURCE.read_text(encoding="utf-8"))

    def test_prompts_data_and_existing_evaluator(self):
        self.assertEqual(len(runner.PROMPTS["runs"]), 5)
        self.assertIn("goal test function Come up", runner.prompt(1, "goal"))
        for attempt in range(1, 6):
            prompt = runner.prompt(attempt, "successor")
            self.assertEqual("not exactly 5 character long" in prompt, attempt != 1)
            self.assertEqual(hashlib.sha256(prompt.encode()).hexdigest(),
                             runner.PROMPTS["runs"][attempt - 1]["successor_sha256"])
        example = runner.prompt(1, "successor").split("horizontal_answers =", 1)[1]
        namespace = {}
        exec(compile("horizontal_answers =" + example, "<published-example>", "exec"), namespace)
        inputs, references, hashes = runner.load_inputs()
        self.assertEqual([p["id"] for p in inputs], list(range(20)))
        self.assertEqual(namespace["horizontal_answers"], inputs[0]["horizontal_answers"])
        self.assertEqual(namespace["vertical_answers"], inputs[0]["vertical_answers"])
        self.assertEqual(len(references), 20)
        self.assertEqual(hashes["puzzles_file_sha256"], "ed0d5c5110b8864a2b8629a615762d0068150ea29a82f6c2e455c9676e01b0c6")
        self.assertEqual(hashes["candidate_file_sha256"], "fdc7b570e9349a63b463718a4a9ffa5116fc106162866563805c015c77866892")
        self.assertEqual(sum(len(w) != 5 for p in inputs for slot in p["horizontal_answers"] + p["vertical_answers"] for w in slot), 431)
        self.assertEqual(sum(len(slot) - len(set(slot)) for p in inputs for slot in p["horizontal_answers"] + p["vertical_answers"]), 137)
        evaluator, problems, boards, _ = runner.load_existing_evaluation_context()
        self.assertEqual(len(problems), len(boards))
        self.assertTrue(evaluator(boards[0], problems[0], boards[0])["puzzle_correct"])

    def test_pair_caching_detection_and_pilot_gate(self):
        client = self.client(self.raw(SUCCESSOR), self.raw(GOAL))
        self.assertEqual(runner.generate_pair(1, client, self.config)["status"], "READY")
        self.assertEqual(runner.generate_pair(1, client, self.config)["status"], "READY")
        calls = client.with_options.return_value.chat.completions.with_raw_response.create.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual([set(c.kwargs) for c in calls], [{"model", "messages"}] * 2)
        self.assertEqual([m["role"] for m in calls[1].kwargs["messages"]], ["user", "assistant", "user"])
        check = runner.check_attempt(1)
        self.assertEqual(check["status"], "PASS")
        self.assertEqual([s["entrypoint"] for s in check["selections"]], ["successor_states", "goal_test"])
        self.assertEqual(check["selections"][0]["parameter_roles"], ["horizontal", "state", "vertical"])
        evaluator, problems, boards, _ = runner.load_existing_evaluation_context()
        pilot = runner.run_puzzle(1, 0, evaluator, problems[0], boards[0], allow_evaluation=True)
        self.assertEqual(pilot["status"], "GOAL_FOUND")
        self.assertFalse(pilot["evaluation"]["candidate_consistent"])
        with self.assertRaisesRegex(RuntimeError, "pilot lacks"):
            runner.assert_pilot_gate(evaluator, problems[0], boards[0])
        valid = dict(pilot, evaluation={"format_valid": True, "complete": True,
                                        "candidate_consistent": True, "puzzle_correct": False})
        with patch.object(runner, "run_puzzle", return_value=valid):
            self.assertEqual(runner.assert_pilot_gate(evaluator, problems[0], boards[0]), valid)
        summary = runner.summarize()[0]
        self.assertEqual((summary["generation_api_attempts"], summary["generation_successful_responses"],
                          summary["generation_total_recorded_tokens"]), (2, 2, 60))

    def test_five_initial_pairs_use_ten_calls_and_cache(self):
        responses = [response for _ in range(5) for response in (self.raw(SUCCESSOR), self.raw(GOAL))]
        client = self.client(*responses)
        for attempt in range(1, 6):
            self.assertEqual(runner.generate_pair(attempt, client, self.config, check_after=True)["status"], "READY")
        self.assertEqual(client.with_options.return_value.chat.completions.with_raw_response.create.call_count, 10)
        for attempt in range(1, 6):
            self.assertEqual(runner.generate_pair(attempt, client, self.config, check_after=True)["status"], "READY")
        self.assertEqual(client.with_options.return_value.chat.completions.with_raw_response.create.call_count, 10)
        self.assertEqual(sum(row["generation_api_attempts"] for row in runner.summarize()), 10)

    def test_unsafe_ambiguous_and_unsupported_source_fail_closed(self):
        example_reply = ("```python\n" + SUCCESSOR + "\n```\nFor example:\n"
                         "```python\nstate = [[None] * 5 for _ in range(5)]\nnext_states = successors(state, horizontal_answers, vertical_answers)\n```")
        self.assertEqual(runner.extract_python(example_reply).strip(), SUCCESSOR)
        with self.assertRaisesRegex(ValueError, "ambiguous function definitions"):
            runner.extract_python("```python\n" + SUCCESSOR + "\n```\n```python\n" + GOAL + "\n```")
        cases = [
            ("import os\ndef successor_states(state, horizontal_answers, vertical_answers):\n    return []", "Unexpected import"),
            ("def successor_states(state, horizontal_answers, vertical_answers):\n    open('x')\n    return []", "Unexpected operation"),
            ("def successor_states(state, horizontal_answers, vertical_answers):\n    return []\ndef generate_successors(state, horizontal_answers, vertical_answers):\n    return []", "ambiguous"),
            ("def successor_states(state, candidates):\n    return []", "expected state"),
        ]
        for index, (source, reason) in enumerate(cases, 1):
            with self.subTest(index=index):
                with self.assertRaisesRegex(ValueError, reason):
                    tree = runner._safe_source_tree(source)
                    runner._detect_entrypoint(tree, "successor")
        client = self.client(self.raw("import subprocess\ndef successor_states(state, horizontal_answers, vertical_answers):\n    return []"), self.raw(GOAL))
        self.assertEqual(runner.generate_pair(2, client, self.config, check_after=True)["status"], "FAILED")
        summary = runner.summarize()[1]
        self.assertEqual(summary["source_check"], "FAILED")
        self.assertEqual(summary["not_evaluated_due_failed_check"], 20)

    def test_saved_two_fence_reply_extracts_function_without_new_call(self):
        reply = ("A successor function follows.\n```python\n" + SUCCESSOR
                 + "\n```\nFor example:\n```python\nstate = [[None] * 5 for _ in range(5)]\n```")
        client = self.client(self.raw(reply), self.raw(GOAL))
        self.assertEqual(runner.generate_pair(1, client, self.config)["status"], "READY")
        source_path = runner.attempt_folder(1) / "01_successor_source.py"
        source_path.unlink()  # Simulate a previously saved raw reply without extraction.
        self.assertEqual(runner.check_attempt(1)["status"], "PASS")
        self.assertEqual(source_path.read_text(encoding="utf-8").strip(), SUCCESSOR)
        self.assertEqual(client.with_options.return_value.chat.completions.with_raw_response.create.call_count, 2)

    def test_external_timeout_is_resource_limited(self):
        looping = "def successor_states(state, horizontal_answers, vertical_answers):\n    while True:\n        pass"
        never_goal = "def goal_test(state, horizontal_answers, vertical_answers):\n    return False"
        client = self.client(self.raw(looping), self.raw(never_goal))
        self.assertEqual(runner.generate_pair(1, client, self.config, check_after=True)["status"], "READY")
        evaluator, problems, boards, _ = runner.load_existing_evaluation_context()
        result = runner.run_puzzle(1, 0, evaluator, problems[0], boards[0],
                                   allow_evaluation=True, time_limit_seconds=0.2)
        self.assertEqual(result["status"], "RESOURCE_LIMITED")
        self.assertEqual(result["time_limit_seconds"], 0.2)
        self.assertEqual(runner.summarize()[0]["resource_limited"], 1)

    def test_failure_records_and_resume_guards(self):
        timeout_client = self.client(TimeoutError("mock timeout"))
        self.assertEqual(runner.generate_pair(1, timeout_client, self.config)["status"], "FAILED")
        self.assertTrue((runner.attempt_folder(1) / "01_successor_error.json").exists())
        self.assertEqual(runner.generate_pair(1, timeout_client, self.config)["status"], "FAILED")
        self.assertEqual(timeout_client.with_options.return_value.chat.completions.with_raw_response.create.call_count, 1)
        request = runner.make_request(2, "successor", self.config)
        runner.save_new_json(runner.attempt_folder(2) / "01_successor_request.json", request)
        with self.assertRaisesRegex(RuntimeError, "ambiguous call"):
            runner.generate_pair(2, timeout_client, self.config)
        self.assertEqual(timeout_client.with_options.return_value.chat.completions.with_raw_response.create.call_count, 1)
        with self.assertRaisesRegex(RuntimeError, "saved request differs"):
            runner.generation_step(1, "successor", timeout_client,
                                   dict(self.config, AZURE_OPENAI_DEPLOYMENT="changed"), allow_paid=True)

    def test_authentication_failure_stops_generation(self):
        class AuthenticationError(Exception):
            pass
        client = self.client(AuthenticationError("mock auth failure"))
        with self.assertRaises(AuthenticationError):
            runner.generate_pair(1, client, self.config)
        self.assertTrue((runner.attempt_folder(1) / "01_successor_error.json").exists())
        self.assertEqual(client.with_options.return_value.chat.completions.with_raw_response.create.call_count, 1)


if __name__ == "__main__":
    unittest.main()
