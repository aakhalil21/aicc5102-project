"""Mocked checks for pinned crossword DFS extraction and recording transport."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import runner


class FakeEnv:
    def __init__(self):
        self.cache = {}
        self.prompt_status_cache = {}
        self.board_gt = list("AAAAA" * 5)
        self.reset(0)

    def reset(self, index):
        self.idx = index
        self.board = ["_"] * 25
        self.status = [0] * 10
        self.steps = 0
        return self.render()

    def render(self):
        return "same synthetic empty state"

    def step(self, action):
        self.board[:5] = list("AAAAA")
        self.steps += 1
        self.status[0] = 1
        info = {"r_word": 0.1, "r_letter": 0.2, "r_game": False}
        return self.render(), False, False, info


def fake_sources(gpt):
    def parse_response(text):
        return [("h1. aaaaa", 0.5)] if "h1. aaaaa (high)" in text else None

    def dfs(env, actions, infos, time_limit, prune, max_per_state):
        prompt = env.render()
        if prompt not in env.cache:
            replies = gpt("synthetic proposal", model="gpt-4", n=8)
            env.cache[prompt] = {"h1. aaaaa": sum(bool(parse_response(x)) for x in replies) * 0.5}
        if "synthetic value" not in env.prompt_status_cache:
            env.prompt_status_cache["synthetic value"] = gpt("synthetic value")[0]
        env.step("h1. aaaaa")
        infos.append({"total_step": 0, "env_step": 1, "actions": ["h1. aaaaa"],
                      "info": {"r_word": 0.1, "r_letter": 0.2, "r_game": False},
                      "count": {"sure": 1, "maybe": 0, "impossible": 0}})

    return FakeEnv, {"dfs": dfs, "parse_response": parse_response}


class OfflineCrosswordToT(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch.object(runner, "RESULTS", Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.config = {"AZURE_OPENAI_ENDPOINT": "https://example.invalid",
                       "AZURE_OPENAI_DEPLOYMENT": "gpt-6-luna-2",
                       "AZURE_OPENAI_API_VERSION": "2024-12-01-preview"}

    def client(self, effects=None):
        client = MagicMock()
        calls = []

        def create(**kwargs):
            calls.append(kwargs)
            if effects:
                effect = effects.pop(0)
                if isinstance(effect, Exception):
                    raise effect
                return effect
            n = kwargs["n"]
            content = "h1. aaaaa (high)" if n == 8 else "sure"
            body = {"model": "mock", "choices": [{"index": i, "finish_reason": "stop",
                    "message": {"content": content}} for i in range(n)],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 20,
                              "total_tokens": 30}}
            raw = MagicMock()
            raw.text = json.dumps(body)
            return raw

        client.chat.completions.with_raw_response.create.side_effect = create
        return client, calls

    def test_source_fidelity_and_mapping(self):
        record = runner.source_check()
        self.assertEqual(record["upstream_indices"], list(range(0, 100, 5)))
        provenance = runner.read_json(runner.PROVENANCE)
        for name, expected in provenance["git_blob_sha1"].items():
            data = (runner.VENDOR / name).read_bytes()
            blob = b"blob " + str(len(data)).encode() + b"\0" + data
            self.assertEqual(hashlib.sha1(blob).hexdigest(), expected)
        env_class, namespace = runner._install_sources(lambda *a, **k: ["h1. aaaaa (high)"] * k.get("n", 1))
        self.assertEqual(namespace["dfs"].__code__.co_filename, str(runner.NOTEBOOK) + ":cell7")
        self.assertEqual(namespace["parse_response"]("h1. aaaaa (high)"), [("h1. aaaaa", 0.5)])
        self.assertIn("An agendum", env_class().reset(0))

    def test_actual_request_payload_and_cross_puzzle_cache_resume(self):
        client, calls = self.client()
        with patch.object(runner, "_install_sources", side_effect=fake_sources):
            first = runner.run_one(0, self.config, client)
            self.assertEqual(first["status"], "SEARCH_COMPLETED")
            self.assertEqual(first["diagnostics"]["batch_gate"], "PASS_FUNCTIONING_PIPELINE")
            self.assertEqual(first["cost"]["api_attempts"], 2)
            self.assertEqual(first["cost"]["generated_completions"], 9)
            self.assertEqual(runner.run_one(0, self.config, client), first)
            second = runner.run_one(1, self.config, client)
        self.assertEqual(len(calls), 2)  # Both synthetic prompts hit the cross-puzzle caches.
        self.assertEqual(second["cost"]["api_attempts"], 0)
        self.assertEqual([call["n"] for call in calls], [8, 1])
        self.assertTrue(all(set(call) == {"model", "messages", "n", "stop"} for call in calls))
        self.assertTrue(all(call["stop"] is None for call in calls))
        self.assertEqual(runner.summary()["batch_total_cost_including_pilot_once"]["api_attempts"], 2)
        self.assertEqual(runner.summary()["not_run"], 18)

    def test_isolated_timeout_and_next_puzzle(self):
        client, calls = self.client(effects=[TimeoutError("mock timeout")])
        with patch.object(runner, "_install_sources", side_effect=fake_sources):
            first = runner.run_one(0, self.config, client)
            self.assertEqual(first["status"], "OPERATIONAL_FAILURE")
            second = runner.run_one(1, self.config, client)
        self.assertEqual(second["status"], "SEARCH_COMPLETED")
        self.assertEqual(first["cost"]["error_records"], 1)
        self.assertEqual(runner.summary()["operational_failures"], 1)
        self.assertEqual(runner.summary()["planned_puzzles"], 20)

    def test_authentication_stops_and_saves_result(self):
        class AuthenticationError(Exception):
            status_code = 401
        client, _ = self.client(effects=[AuthenticationError("bad key")])
        with patch.object(runner, "_install_sources", side_effect=fake_sources):
            with self.assertRaises(runner.SystematicFailure):
                runner.run_one(0, self.config, client)
        self.assertEqual(runner.read_json(runner.puzzle_folder(0) / "result.json")["status"], "SYSTEMATIC_STOP")
        self.assertEqual(runner.summary()["systematic_stops"], 1)

    def test_unsupported_parameter_stops(self):
        class BadRequestError(Exception):
            status_code = 400
        client, _ = self.client(effects=[BadRequestError("unsupported n")])
        with patch.object(runner, "_install_sources", side_effect=fake_sources):
            with self.assertRaises(runner.SystematicFailure):
                runner.run_one(0, self.config, client)
        self.assertEqual(runner.summary()["systematic_stops"], 1)

    def test_batch_stops_after_later_authentication_error(self):
        class AuthenticationError(Exception):
            status_code = 401

        pilot_client, _ = self.client()
        with patch.object(runner, "_install_sources", side_effect=fake_sources):
            runner.run_one(0, self.config, pilot_client)
        bad_client, calls = self.client(effects=[AuthenticationError("bad key")])
        with patch.object(runner, "require_compatibility"), \
             patch.object(runner, "_install_sources", side_effect=fake_sources), \
             patch.object(FakeEnv, "render", lambda self: f"synthetic state {self.idx}"):
            with self.assertRaises(runner.SystematicFailure):
                runner.batch(self.config, bad_client)
        self.assertEqual(len(calls), 1)
        self.assertEqual(runner.summary()["systematic_stops"], 1)
        self.assertEqual(runner.summary()["not_run"], 18)

    def test_truncated_reply_is_saved_and_next_puzzle_runs(self):
        body = {"model": "mock", "choices": [{"index": i, "finish_reason": "length",
                "message": {"content": "h1. aaaaa (high)"}} for i in range(8)],
                "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30}}
        raw = MagicMock()
        raw.text = json.dumps(body)
        client, calls = self.client(effects=[raw])
        with patch.object(runner, "_install_sources", side_effect=fake_sources):
            first = runner.run_one(0, self.config, client)
            second = runner.run_one(1, self.config, client)
        self.assertEqual(first["status"], "RESPONSE_FAILURE")
        self.assertEqual(second["status"], "SEARCH_COMPLETED")
        self.assertEqual(first["cost"]["successful_responses"], 1)
        self.assertEqual(first["cost"]["generated_completions"], 8)
        self.assertEqual(first["cost"]["missing_usage"], 0)
        self.assertEqual(len(calls), 3)  # One failed n=8 response, then n=8 and n=1.

    def test_empty_reply_is_saved_without_retry(self):
        body = {"model": "mock", "choices": [{"index": i, "finish_reason": "stop",
                "message": {"content": ""}} for i in range(8)], "usage": None}
        raw = MagicMock()
        raw.text = json.dumps(body)
        client, calls = self.client(effects=[raw])
        with patch.object(runner, "_install_sources", side_effect=fake_sources):
            outcome = runner.run_one(0, self.config, client)
        self.assertEqual(outcome["status"], "RESPONSE_FAILURE")
        self.assertEqual(outcome["cost"]["missing_usage"], 1)
        self.assertEqual(len(calls), 1)

    def test_server_error_continues_to_next_puzzle(self):
        class InternalServerError(Exception):
            status_code = 500
        client, calls = self.client(effects=[InternalServerError("mock 500")])
        with patch.object(runner, "_install_sources", side_effect=fake_sources):
            first = runner.run_one(0, self.config, client)
            second = runner.run_one(1, self.config, client)
        self.assertEqual((first["status"], second["status"]),
                         ("OPERATIONAL_FAILURE", "SEARCH_COMPLETED"))
        self.assertEqual(first["cost"]["error_records"], 1)

    def test_native_eight_sample_compatibility_is_cached(self):
        client, calls = self.client()
        first = runner.compatibility(self.config, client)
        second = runner.compatibility(self.config, client)
        self.assertEqual((first["status"], second["status"]), ("new_pass", "saved_pass"))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["n"], 8)
        self.assertEqual(set(calls[0]), {"model", "messages", "n", "stop"})
        self.assertEqual(runner.summary()["compatibility_cost_separate"]["api_attempts"], 1)

    def test_interrupted_request_not_replayed(self):
        folder = runner.puzzle_folder(0) / "calls/call_000000"
        runner.save_new(folder / "request.json", {"partial": True})
        client, calls = self.client()
        result = runner.run_one(0, self.config, client)
        self.assertEqual(result["status"], "OPERATIONAL_FAILURE")
        self.assertEqual(result["cost"]["ambiguous_attempts"], 1)
        self.assertEqual(calls, [])

    def test_pilot_blocks_systematic_unparsed_proposals(self):
        def no_progress(gpt):
            def dfs(env, actions, infos, time_limit, prune, max_per_state):
                env.cache[env.render()] = {}
                gpt("synthetic proposal", model="gpt-4", n=8)
            return FakeEnv, {"dfs": dfs, "parse_response": lambda text: None}

        client, _ = self.client()
        with patch.object(runner, "_install_sources", side_effect=no_progress):
            outcome = runner.run_one(0, self.config, client)
        self.assertEqual(outcome["diagnostics"]["batch_gate"], "BLOCK_SYSTEMATIC_FORMAT")
        with patch.object(runner, "require_compatibility"):
            with self.assertRaisesRegex(RuntimeError, "blocks batch"):
                runner.batch(self.config, client)

    def test_independent_evaluation(self):
        ref = list("ABCDE" * 5)
        correct = ["ABCDE"] * 5
        self.assertEqual(runner._independent_evaluation(correct, ref)["exact_board"], True)
        self.assertEqual(runner._independent_evaluation(["_____"] * 5, ref)["exact_board"], False)
        self.assertEqual(runner.summary()["not_run"], 20)
        self.assertIsNone(runner.summary()["paper_deepest_exact_boards"])


if __name__ == "__main__":
    unittest.main()
