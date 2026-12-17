"""Offline evidence and mocks for the separate value-label formatting arm."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import format_adaptation as adapted



def offline_test_config(upstream_module):
    """These tests use mocked clients and never call Azure. Use the real .env settings when
    present; otherwise use the saved non-secret settings and a dummy key, so the offline tests
    also run on a computer without an API key (e.g. a marker's clone)."""
    try:
        return upstream_module.config_from_env()
    except RuntimeError:
        import json
        root = Path(__file__).resolve().parents[2]
        req = json.loads((root / "results/crosswords/tos_paper_reproduction_v1/attempt_01/"
                          "01_successor_request.json").read_text(encoding="utf-8"))
        return {"AZURE_OPENAI_API_KEY": "offline-test-key-not-used", "AZURE_OPENAI_ENDPOINT": req["endpoint"],
                "AZURE_OPENAI_DEPLOYMENT": req["payload"]["model"], "AZURE_OPENAI_API_VERSION": req["api_version"]}

def require_local_archive(test, paths):
    """Skip (not fail) when a file that is excluded from Git by design is missing, the same idea as the notebooks'
    %%needs_local_archive. These files live in the local raw-log archive (reports/evidence_archive_handoff.md)."""
    missing = [Path(p) for p in paths if not Path(p).exists()]
    if missing:
        first = missing[0].relative_to(adapted.upstream.ROOT).as_posix()
        more = f" (and {len(missing) - 1} more)" if len(missing) > 1 else ""
        test.skipTest(f"needs local archive: {first}{more}; see reports/evidence_archive_handoff.md")


# puzzle 2's prompt-rejection continuation is checked against the SHA-256 of its excluded cache_after.json
CONTINUATION_CACHE = adapted.RESULTS / "puzzle_02" / "cache_after.json"


class FormatAdaptationOffline(unittest.TestCase):
    def test_saved_prompt_rejection_continuation_reuses_progress_without_api(self):
        require_local_archive(self, [CONTINUATION_CACHE])
        original = adapted.upstream.read_json(adapted.RESULTS / "puzzle_02/result.json")
        self.assertEqual(original["status"], "SYSTEMATIC_STOP")
        self.assertEqual(len(original["infos"]), 92)
        self.assertEqual(original["cost"]["successful_responses"], 79)
        self.assertEqual(original["cost"]["error_records"], 1)
        self.assertEqual(adapted._effective_result(original)["status"], "PROMPT_REJECTION")
        summary = adapted.summary()
        self.assertEqual((summary["completed_search"], summary["prompt_rejections"],
                          summary["systematic_stops"], summary["not_run"]), (10, 1, 0, 0))
        self.assertEqual(summary["rows"][2]["historical_status"], "SYSTEMATIC_STOP")
        config = offline_test_config(adapted.upstream)
        client = MagicMock()
        seen = []
        original_run_one = adapted._ORIGINAL_RUN_ONE

        def stop_before_new_call(puzzle_id, cfg, supplied_client=None):
            seen.append(puzzle_id)
            if puzzle_id == 3:
                cache = adapted.upstream._previous_cache(3)
                self.assertEqual(cache, adapted.upstream.read_json(
                    adapted.RESULTS / "puzzle_02/cache_after.json"))
                raise RuntimeError("stopped offline before puzzle 3")
            return original_run_one(puzzle_id, cfg, supplied_client)

        with patch.object(adapted, "_ORIGINAL_RUN_ONE", side_effect=stop_before_new_call):
            with self.assertRaisesRegex(RuntimeError, "stopped offline before puzzle 3"):
                adapted.batch(config, client)
        self.assertEqual(seen, [1, 2, 3])
        self.assertEqual(client.chat.completions.with_raw_response.create.call_count, 0)

    def test_invalid_prompt_isolated_and_other_bad_requests_still_systematic(self):
        class ProviderError(Exception):
            def __init__(self, code, status=400):
                self.status_code = status
                self.body = {"type": "invalid_request_error", "code": code}
                super().__init__(f"provider {code}")

        self.assertEqual(adapted._classify_error(ProviderError("invalid_prompt")),
                         "PROMPT_REJECTION")
        self.assertEqual(adapted._classify_error(ProviderError("unsupported_parameter")),
                         "SYSTEMATIC_PARAMETER")
        self.assertEqual(adapted._classify_error(ProviderError("invalid_prompt", 401)),
                         "SYSTEMATIC_AUTH")

        class FakeEnv:
            def __init__(self):
                self.cache = {}
                self.prompt_status_cache = {}
                self.board_gt = list("AAAAA" * 5)
                self.reset(0)

            def reset(self, idx):
                self.idx = idx
                self.board = ["_"] * 25
                self.status = [0] * 10
                self.steps = 0

            def step(self, action):
                self.steps += 1
                self.board[:5] = list("AAAAA")
                return "state", False, False, {"r_word": 0.1}

        def fake_source(gpt):
            def dfs(env, actions, infos, time_limit, prune, max_per_state):
                proposal = f"synthetic rejected-prompt test proposal {env.idx}"
                replies = gpt(proposal, n=8)
                env.cache[proposal] = {"h1. aaaaa": len(replies)}
                value = f"synthetic rejected-prompt test value {env.idx}"
                env.prompt_status_cache[value] = gpt(value)[0]
                env.step("h1. aaaaa")
                infos.append({"total_step": 0, "env_step": 1, "actions": ["h1. aaaaa"],
                              "info": {"r_word": 0.1},
                              "count": {"sure": 1, "maybe": 0, "impossible": 0}})
            return FakeEnv, {"dfs": dfs, "parse_response": lambda text: [("h1. aaaaa", 0.5)]}

        attempts = []
        client = MagicMock()

        def create(**kwargs):
            attempts.append(kwargs)
            if len(attempts) == 3:
                raise ProviderError("invalid_prompt")
            n = kwargs["n"]
            content = "h1. aaaaa (high)" if n == 8 else "**Sure.**"
            body = {"model": "mock", "choices": [{"index": i, "finish_reason": "stop",
                    "message": {"content": content}} for i in range(n)],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 20,
                              "total_tokens": 30}}
            raw = MagicMock()
            raw.text = json.dumps(body)
            return raw

        client.chat.completions.with_raw_response.create.side_effect = create
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(adapted, "RESULTS", Path(temporary)), \
                 patch.object(adapted.upstream, "_install_sources", side_effect=fake_source):
                config = offline_test_config(adapted.upstream)
                with adapted._isolated():
                    first = adapted.upstream.run_one(0, config, client)
                    rejected = adapted.upstream.run_one(1, config, client)
                    next_puzzle = adapted.upstream.run_one(2, config, client)
                    self.assertEqual(adapted.upstream.run_one(0, config, client), first)
                    self.assertEqual(adapted.upstream.run_one(1, config, client), rejected)
                    self.assertEqual(adapted.upstream._previous_cache(2),
                                     adapted.upstream.read_json(adapted.RESULTS / "puzzle_01/cache_after.json"))
                self.assertEqual((first["status"], rejected["status"], next_puzzle["status"]),
                                 ("SEARCH_COMPLETED", "PROMPT_REJECTION", "SEARCH_COMPLETED"))
                error = adapted.upstream.read_json(adapted.RESULTS / "puzzle_01/calls/call_000000/error.json")
                self.assertEqual(error["classification"], "PROMPT_REJECTION")
                self.assertEqual(rejected["cost"]["error_records"], 1)
                self.assertEqual(len(attempts), 5)
                summary = adapted.summary()
                self.assertEqual((summary["planned_puzzles"], summary["prompt_rejections"],
                                  summary["not_run"]), (20, 1, 17))
                self.assertEqual(summary["batch_total_cost_including_pilot_once"]["api_attempts"], 5)

    def test_adapted_batch_still_stops_on_auth_and_unsupported_parameter(self):
        class ProviderError(Exception):
            def __init__(self, status, code):
                self.status_code = status
                self.body = {"type": "invalid_request_error", "code": code}
                super().__init__(f"provider {code}")

        class FakeEnv:
            def __init__(self):
                self.cache = {}
                self.prompt_status_cache = {}
                self.board_gt = list("AAAAA" * 5)
                self.reset(0)

            def reset(self, idx):
                self.idx = idx
                self.board = ["_"] * 25
                self.status = [0] * 10
                self.steps = 0

        def fake_source(gpt):
            def dfs(env, actions, infos, time_limit, prune, max_per_state):
                gpt("synthetic batch-stop proposal", n=8)
            return FakeEnv, {"dfs": dfs, "parse_response": lambda text: []}

        for status, code in ((401, "invalid_prompt"), (400, "unsupported_parameter")):
            with self.subTest(status=status, code=code), tempfile.TemporaryDirectory() as temporary:
                with patch.object(adapted, "RESULTS", Path(temporary)), \
                     patch.object(adapted.upstream, "_install_sources", side_effect=fake_source):
                    config = offline_test_config(adapted.upstream)
                    client = MagicMock()
                    client.chat.completions.with_raw_response.create.side_effect = ProviderError(status, code)
                    with adapted._isolated():
                        adapted.upstream.ensure_manifest(config)
                        folder = adapted.upstream.puzzle_folder(0)
                        adapted.upstream.save_new(folder / "cache_after.json", {
                            "proposal_cache": {}, "value_cache": {}})
                        adapted.upstream.save_new(folder / "result.json", {
                            "puzzle_id": 0, "status": "SEARCH_COMPLETED",
                            "manifest_sha256": adapted.upstream.json_sha(adapted.upstream.manifest(config)),
                            "diagnostics": {"batch_gate": "PASS_FUNCTIONING_PIPELINE"}, "cost": {}})
                    with self.assertRaises(adapted.upstream.SystematicFailure):
                        adapted.batch(config, client)
                    result = adapted.upstream.read_json(adapted.RESULTS / "puzzle_01/result.json")
                    self.assertEqual(result["status"], "SYSTEMATIC_STOP")
                    self.assertEqual(adapted.summary()["not_run"], 18)
                    self.assertEqual(client.chat.completions.with_raw_response.create.call_count, 1)

    def test_saved_pilot_replay_and_value_labels(self):
        with patch.object(adapted.upstream, "config_from_env",
                          return_value=offline_test_config(adapted.upstream)):
            result = adapted.offline_audit()
        self.assertEqual(result["original_pilot_gate"], "BLOCK_SYSTEMATIC_FORMAT")
        self.assertEqual(result["value_responses"], 27)
        self.assertEqual(result["upstream_recognized"], 0)
        self.assertEqual(result["strict_format_labels"], {"sure": 17, "maybe": 3, "impossible": 7})
        self.assertEqual(result["original_replay"]["call_positions"], 42)
        self.assertTrue(result["original_replay"]["infos_identical"])
        self.assertTrue(result["original_replay"]["caches_identical"])
        replay = result["adapted_read_only_replay"]
        self.assertEqual(replay["saved_responses_reused"], 10)
        self.assertEqual(replay["visited_states_before_stop"], 3)
        self.assertEqual(replay["counts"][-1]["impossible"], 1)
        self.assertIsNotNone(replay["first_new_request"])

    def test_minimal_extraction_rejects_ambiguous_text(self):
        for raw, expected in (
            ("**Sure.** The word fits.", "sure"),
            ("A nozzle: **impossible**. Other words do not fit.", "impossible"),
            ("An answer. **Sure**.", "sure"),
            ("Maybe. It is unlikely.", "maybe"),
        ):
            self.assertEqual(adapted.normalize_value(raw), (expected, expected))
        for raw in ("I am not sure.", "Maybe at first. Impossible now.", "No clear label",
                    "Sure. On reflection, I am not sure.",
                    "**Sure.** This is not actually sure.",
                    'The example says "sure".',
                    'Sure. The quoted example is "sure".',
                    "Example: **sure**.",
                    "Possible outputs: sure",
                    "Maybe, but impossible is also plausible."):
            self.assertEqual(adapted.normalize_value(raw), (raw, None))

    def test_exact_original_calls_reused_and_timeout_never_resent(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(adapted, "RESULTS", Path(temporary)):
                config = offline_test_config(adapted.upstream)
                client = MagicMock()
                with adapted._isolated():
                    transport = adapted.FormattingTransport(config, 0, client)
                    first = adapted.upstream.read_json(
                        adapted.ORIGINAL / "puzzle_00/calls/call_000000/request.json")
                    proposal = transport(first["api_kwargs"]["messages"][0]["content"], n=8)
                    self.assertEqual(len(proposal), 8)
                    value_request = adapted.upstream.read_json(
                        adapted.ORIGINAL / "puzzle_00/calls/call_000001/request.json")
                    self.assertEqual(transport(value_request["api_kwargs"]["messages"][0]["content"]), ["sure"])
                    cost = adapted._cost(adapted.upstream.puzzle_folder(0))
                    self.assertEqual(cost["api_attempts"], 0)
                    self.assertEqual(cost["reused_saved_responses"], 2)
                    self.assertEqual(cost["reused_completion_choices"], 9)
                    resumed = adapted.FormattingTransport(config, 0, client)
                    self.assertEqual(len(resumed(first["api_kwargs"]["messages"][0]["content"], n=8)), 8)
                    self.assertEqual(resumed(value_request["api_kwargs"]["messages"][0]["content"]), ["sure"])
                    self.assertEqual(adapted._cost(adapted.upstream.puzzle_folder(0)), cost)

                    timeout_request = adapted.upstream.read_json(
                        adapted.ORIGINAL / "puzzle_00/calls/call_000041/request.json")
                    transport.cursor = 41
                    with self.assertRaises(adapted.upstream.OperationalFailure):
                        transport(timeout_request["api_kwargs"]["messages"][0]["content"], n=8)
                    cost = adapted._cost(adapted.upstream.puzzle_folder(0))
                    self.assertEqual(cost["api_attempts"], 0)
                    self.assertEqual(cost["reused_saved_errors"], 1)
                    resumed_timeout = adapted.FormattingTransport(config, 0, client)
                    resumed_timeout.cursor = 41
                    with self.assertRaises(adapted.upstream.OperationalFailure):
                        resumed_timeout(timeout_request["api_kwargs"]["messages"][0]["content"], n=8)
                    self.assertEqual(adapted._cost(adapted.upstream.puzzle_folder(0)), cost)
                self.assertEqual(client.chat.completions.with_raw_response.create.call_count, 0)

    def test_reused_response_provenance_is_checked_on_resume(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(adapted, "RESULTS", Path(temporary)):
                config = offline_test_config(adapted.upstream)
                client = MagicMock()
                original = adapted.upstream.read_json(
                    adapted.ORIGINAL / "puzzle_00/calls/call_000000/request.json")
                prompt = original["api_kwargs"]["messages"][0]["content"]
                with adapted._isolated():
                    adapted.FormattingTransport(config, 0, client)(prompt, n=8)
                    record_path = adapted.upstream.puzzle_folder(0) / "calls/call_000000/response.json"
                    record = adapted.upstream.read_json(record_path)
                    record["source_response_sha256"] = "wrong"
                    record_path.write_text(json.dumps(record), encoding="utf-8")
                    with self.assertRaisesRegex(RuntimeError, "source outcome changed"):
                        adapted.FormattingTransport(config, 0, client)(prompt, n=8)
                self.assertEqual(client.chat.completions.with_raw_response.create.call_count, 0)

    def test_adapted_batch_refuses_its_own_systematic_gate(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(adapted, "RESULTS", Path(temporary)):
                config = offline_test_config(adapted.upstream)
                with adapted._isolated():
                    adapted.upstream.ensure_manifest(config)
                    pilot_path = adapted.upstream.puzzle_folder(0) / "result.json"
                    adapted.upstream.save_new(pilot_path, {
                        "puzzle_id": 0, "status": "OPERATIONAL_FAILURE",
                        "manifest_sha256": adapted.upstream.json_sha(adapted.upstream.manifest(config)),
                        "diagnostics": {"batch_gate": "BLOCK_SYSTEMATIC_FORMAT"}, "cost": {}})
                client = MagicMock()
                with self.assertRaisesRegex(RuntimeError, "BLOCK_SYSTEMATIC_FORMAT"):
                    adapted.batch(config, client)
                self.assertEqual(client.chat.completions.with_raw_response.create.call_count, 0)

    def test_separate_mock_pilot_keeps_gate_and_costs(self):
        class FakeEnv:
            def __init__(self):
                self.cache = {}
                self.prompt_status_cache = {}
                self.board_gt = list("AAAAA" * 5)
                self.reset(0)

            def reset(self, idx):
                self.idx = idx
                self.board = ["_"] * 25
                self.status = [0] * 10
                self.steps = 0
                return "synthetic board"

            def step(self, action):
                self.steps += 1
                self.board[:5] = list("AAAAA")
                return "synthetic board", False, False, {"r_word": 0.1, "r_letter": 0.2, "r_game": False}

        def fake_source(gpt):
            def dfs(env, actions, infos, time_limit, prune, max_per_state):
                proposal = gpt("new synthetic proposal", n=8)
                env.cache["synthetic board"] = {"h1. aaaaa": len(proposal)}
                value = gpt("new synthetic value")[0]
                env.prompt_status_cache["new synthetic value"] = value
                env.step("h1. aaaaa")
                infos.append({"total_step": 0, "env_step": 1, "actions": ["h1. aaaaa"],
                              "info": {"r_word": 0.1},
                              "count": {"sure": int(value == "sure"), "maybe": 0,
                                        "impossible": 0}})

            return FakeEnv, {"dfs": dfs, "parse_response": lambda text: [("h1. aaaaa", 0.5)]}

        client = MagicMock()

        def create(**kwargs):
            n = kwargs["n"]
            content = "h1. aaaaa (high)" if n == 8 else "**Sure.** The word fits."
            body = {"model": "mock", "choices": [{"index": i, "finish_reason": "stop",
                    "message": {"content": content}} for i in range(n)],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30}}
            raw = MagicMock()
            raw.text = json.dumps(body)
            return raw

        client.chat.completions.with_raw_response.create.side_effect = create
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(adapted, "RESULTS", Path(temporary)), \
                 patch.object(adapted.upstream, "_install_sources", side_effect=fake_source):
                config = offline_test_config(adapted.upstream)
                outcome = adapted.pilot(config, client)
                self.assertEqual(outcome["status"], "SEARCH_COMPLETED")
                self.assertEqual(outcome["diagnostics"]["batch_gate"], "PASS_FUNCTIONING_PIPELINE")
                self.assertEqual(outcome["diagnostics"]["raw_upstream_recognized_value_labels"], 0)
                self.assertEqual(outcome["diagnostics"]["normalized_value_labels"], 1)
                self.assertEqual(outcome["cost"]["api_attempts"], 2)
                self.assertEqual(outcome["cost"]["reused_saved_responses"], 0)
                self.assertEqual(adapted.summary()["not_run"], 19)
                self.assertEqual(client.chat.completions.with_raw_response.create.call_count, 2)


if __name__ == "__main__":
    unittest.main()
