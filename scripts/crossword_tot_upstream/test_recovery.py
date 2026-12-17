"""Offline saved-prefix and mocked paid-call checks for bounded recovery."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import recovery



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
        self.board[:5] = list("AAAAA")
        self.steps += 1
        return "state", False, False, {"r_word": 0.1}


def fake_source(gpt):
    def dfs(env, actions, infos, time_limit, prune, max_per_state):
        proposal = f"recovery fixture proposal {env.idx}"
        replies = gpt(proposal, n=8)
        env.cache[proposal] = {"h1. aaaaa": len(replies)}
        value = f"recovery fixture value {env.idx}"
        env.prompt_status_cache[value] = gpt(value)[0]
        env.step("h1. aaaaa")
        infos.append({"total_step": 0, "env_step": 1, "actions": ["h1. aaaaa"],
                      "info": {"r_word": 0.1},
                      "count": {"sure": 1, "maybe": 0, "impossible": 0}})
    return FakeEnv, {"dfs": dfs, "parse_response": lambda text: [("h1. aaaaa", 0.5)]}


def require_local_archive(test, paths):
    """Skip (not fail) when a file that is excluded from Git by design is missing, the same idea as the notebooks'
    %%needs_local_archive. These files live in the local raw-log archive (reports/evidence_archive_handoff.md)."""
    missing = [Path(p) for p in paths if not Path(p).exists()]
    if missing:
        first = missing[0].relative_to(recovery.upstream.ROOT).as_posix()
        more = f" (and {len(missing) - 1} more)" if len(missing) > 1 else ""
        test.skipTest(f"needs local archive: {first}{more}; see reports/evidence_archive_handoff.md")


# recovery.summary() combines the recovery results with the real initial run (format_adaptation.summary), which
# checks puzzle 2's prompt-rejection continuation against the SHA-256 of its excluded cache_after.json.
CONTINUATION_CACHE = recovery.INITIAL / "puzzle_02" / "cache_after.json"


def real_initial_run_files():
    """Excluded files that diagnose() and audit_initial_prefix() need from the real initial run (the per-call
    response files are read only where they exist; puzzles 11, 16 and 17 failed on their first call)."""
    paths = []
    for puzzle_id in range(20):
        folder = recovery.INITIAL / f"puzzle_{puzzle_id:02d}"
        if recovery.upstream.read_json(folder / "result.json")["status"] != "SEARCH_COMPLETED":
            paths += [folder / "stdout_trace.txt", folder / "cache_after.json"]
    for puzzle_id in recovery.ELIGIBLE_IDS:                       # the audit starts from the previous puzzle's cache
        paths.append(recovery.INITIAL / f"puzzle_{puzzle_id - 1:02d}" / "cache_after.json")
    return paths


class RecoveryOffline(unittest.TestCase):
    def test_real_saved_failures_and_network_disabled_prefixes(self):
        require_local_archive(self, real_initial_run_files())
        rows = recovery.diagnose()
        self.assertEqual(len(rows), 10)
        self.assertEqual([r["puzzle_id"] for r in rows if r["eligible_for_recovery"]],
                         list(recovery.ELIGIBLE_IDS))
        self.assertEqual([r["puzzle_id"] for r in rows if r["kind"] == "provider_prompt_rejection"], [2])
        self.assertEqual({r["kind"] for r in rows if r["eligible_for_recovery"]}, {"timeout"})
        self.assertTrue(all(r["http_status"] is None and r["provider_code"] is None
                            and r["missing_usage"] == 1 and not r["failed_call_has_raw_response"]
                            for r in rows if r["eligible_for_recovery"]))
        for puzzle_id in recovery.ELIGIBLE_IDS:
            checked = recovery.audit_initial_prefix(puzzle_id, offline_test_config(recovery.upstream))
            self.assertTrue(checked["cache_verified"])
            self.assertEqual(checked["visited_states_verified"],
                             len(recovery._initial_result(puzzle_id)["infos"]))

    def _fixture(self, base, puzzle_ids=(3,)):
        initial = base / "initial"
        output = base / "recovery"
        config = offline_test_config(recovery.upstream)
        recovery.upstream.save_new(initial / "manifest.json", {"config": recovery.upstream.public_config(config)})
        for puzzle_id in puzzle_ids:
            recovery.upstream.save_new(initial / f"puzzle_{puzzle_id-1:02d}/cache_after.json",
                                       {"proposal_cache": {}, "value_cache": {}})
            folder = initial / f"puzzle_{puzzle_id:02d}" / "calls"
            if puzzle_id == 3:
                prompt = "recovery fixture proposal 15"
                payload = recovery.upstream.api_kwargs(config, prompt, 8, None)
                request = {"experiment": "fixture", "puzzle_id": 3, "call_index": 0,
                           "config": recovery.upstream.public_config(config), "api_kwargs": payload}
                call = folder / "call_000000"
                recovery.upstream.save_new(call / "request.json", request)
                body = {"model": "mock", "choices": [{"index": i, "finish_reason": "stop",
                        "message": {"content": "h1. aaaaa (high)"}} for i in range(8)],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30}}
                raw = json.dumps(body)
                recovery.upstream.save_new(call / "raw_response.txt", raw, raw=True)
                recovery.upstream.save_new(call / "response.json", {
                    "status": "ok", "request_sha256": recovery.upstream.json_sha(request),
                    "raw_sha256": recovery.upstream.sha(raw.encode()), "body": body,
                    "usage": body["usage"], "duration_seconds": 1.0})
                failed_index, failed_prompt, n = 1, "recovery fixture value 15", 1
            else:
                failed_index, failed_prompt, n = 0, f"recovery fixture proposal {puzzle_id*5}", 8
            failed_request = {"experiment": "fixture", "puzzle_id": puzzle_id,
                              "call_index": failed_index,
                              "config": recovery.upstream.public_config(config),
                              "api_kwargs": recovery.upstream.api_kwargs(config, failed_prompt, n, None)}
            failed = folder / f"call_{failed_index:06d}"
            recovery.upstream.save_new(failed / "request.json", failed_request)
            recovery.upstream.save_new(failed / "error.json", {
                "status": "error", "request_sha256": recovery.upstream.json_sha(failed_request),
                "classification": "OPERATIONAL", "type": "APITimeoutError",
                "message": "Request timed out.", "duration_seconds": 120.0})
        return initial, output, config

    @staticmethod
    def _client(effects):
        client = MagicMock()
        calls = []

        def create(**kwargs):
            calls.append(kwargs)
            effect = effects.pop(0)
            if isinstance(effect, Exception):
                raise effect
            n = kwargs["n"]
            content = "h1. aaaaa (high)" if n == 8 else "**Sure.**"
            body = {"model": "mock", "choices": [{"index": i, "finish_reason": "stop",
                    "message": {"content": content}} for i in range(n)],
                    "usage": {"prompt_tokens": 11, "completion_tokens": 21, "total_tokens": 32}}
            raw = MagicMock()
            raw.text = json.dumps(body)
            return raw

        client.chat.completions.with_raw_response.create.side_effect = create
        return client, calls

    def _patch_fixture(self, initial, output, puzzle_ids):
        return (patch.object(recovery, "INITIAL", initial), patch.object(recovery, "RESULTS", output),
                patch.object(recovery.upstream, "ROOT", initial.parent),
                patch.object(recovery, "ELIGIBLE_IDS", puzzle_ids),
                patch.object(recovery, "diagnose", return_value=[{
                    "puzzle_id": i, "eligible_for_recovery": True} for i in puzzle_ids]),
                patch.object(recovery, "audit_initial_prefix", return_value={"cache_verified": True}),
                patch.object(recovery, "manifest", return_value={"experiment": "mock-recovery"}),
                patch.object(recovery.upstream, "_install_sources", side_effect=fake_source))

    def test_saved_success_replay_then_one_new_call_and_resume_without_cost_duplication(self):
        require_local_archive(self, [CONTINUATION_CACHE])
        with tempfile.TemporaryDirectory() as temporary:
            initial, output, config = self._fixture(Path(temporary))
            client, calls = self._client([None])
            patches = self._patch_fixture(initial, output, (3,))
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
                recovery.run(config, client, sleep=lambda _: None)
                first = recovery._attempt_result(3, 1)
                self.assertEqual(first["status"], "SEARCH_COMPLETED")
                self.assertEqual(first["cost"]["api_attempts"], 1)
                self.assertEqual(first["cost"]["reused_saved_responses"], 1)
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0]["n"], 1)
                linked = recovery.upstream.read_json(output / "attempt_01/puzzle_03/calls/call_000000/response.json")
                self.assertIn("reused_from", linked)
                self.assertEqual(first["cost"]["total_recorded_tokens"], 32)
                recovery.run(config, client, sleep=lambda _: None)
                self.assertEqual(len(calls), 1)
                combined = recovery.summary()
                self.assertEqual(combined["planned_puzzles"], 20)
                self.assertEqual(combined["prompt_rejections"], 1)
                self.assertEqual(combined["completed_search"], 11)
                self.assertEqual(combined["recovery_new_cost"]["api_attempts"], 1)
                self.assertEqual(combined["recovery_new_cost"]["total_recorded_tokens"], 32)
                self.assertEqual(combined["combined_new_cost"]["api_attempts"],
                                 combined["initial_cost"]["api_attempts"] + 1)
                self.assertEqual(combined["rows"][0]["recovery_attempts"], [])
                self.assertEqual(combined["rows"][2]["recovery_attempts"], [])

    def test_failed_call_prompt_must_match_before_any_new_request(self):
        with tempfile.TemporaryDirectory() as temporary:
            initial, output, config = self._fixture(Path(temporary))
            client, calls = self._client([])
            patches = self._patch_fixture(initial, output, (3,))
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
                with recovery._attempt_context(3, 1, config):
                    transport = recovery.RecoveryTransport(config, 3, client)
                    self.assertEqual(len(transport("recovery fixture proposal 15", n=8)), 8)
                    with self.assertRaises(recovery.upstream.SystematicFailure):
                        transport("different failed-call prompt", n=1)
                self.assertEqual(len(calls), 0)

    def test_bounded_timeout_or_server_retry_then_next_puzzle(self):
        require_local_archive(self, [CONTINUATION_CACHE])
        class ServerError(Exception):
            status_code = 503

        for first_error in (TimeoutError("mock timeout"), ServerError("Error code: 503 - service unavailable")):
            with self.subTest(first_error=type(first_error).__name__), tempfile.TemporaryDirectory() as temporary:
                initial, output, config = self._fixture(Path(temporary), (3, 4))
                client, calls = self._client([first_error, TimeoutError("second timeout"), None, None])
                sleeps = []
                patches = self._patch_fixture(initial, output, (3, 4))
                with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
                    recovery.run(config, client, sleep=sleeps.append)
                    self.assertEqual(recovery._attempt_result(3, 1)["status"], "OPERATIONAL_FAILURE")
                    self.assertEqual(recovery._attempt_result(3, 2)["status"], "OPERATIONAL_FAILURE")
                    self.assertEqual(recovery._attempt_result(4, 1)["status"], "SEARCH_COMPLETED")
                    self.assertFalse((output / "attempt_03").exists())
                    self.assertEqual(sleeps, [recovery.BACKOFF_SECONDS])
                    self.assertEqual(len(calls), 4)  # Saved n=8 prefix never reissued.
                    self.assertEqual(recovery.summary()["recovery_new_cost"]["api_attempts"], 4)

    def test_server_failure_then_successful_second_attempt(self):
        require_local_archive(self, [CONTINUATION_CACHE])
        class ServerError(Exception):
            status_code = 503

        with tempfile.TemporaryDirectory() as temporary:
            initial, output, config = self._fixture(Path(temporary))
            client, calls = self._client([ServerError("Error code: 503 - temporarily unavailable"), None])
            sleeps = []
            patches = self._patch_fixture(initial, output, (3,))
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
                recovery.run(config, client, sleep=sleeps.append)
                self.assertEqual(recovery._attempt_result(3, 1)["status"], "OPERATIONAL_FAILURE")
                self.assertEqual(recovery._attempt_result(3, 2)["status"], "SEARCH_COMPLETED")
                self.assertEqual(sleeps, [recovery.BACKOFF_SECONDS])
                self.assertEqual(len(calls), 2)
                self.assertEqual(recovery.summary()["recovery_new_cost"]["api_attempts"], 2)

    def test_provider_rejection_during_recovery_is_not_retried(self):
        require_local_archive(self, [CONTINUATION_CACHE])
        class PromptError(Exception):
            status_code = 400
            body = {"type": "invalid_request_error", "code": "invalid_prompt"}

        with tempfile.TemporaryDirectory() as temporary:
            initial, output, config = self._fixture(Path(temporary))
            client, calls = self._client([PromptError("provider rejected prompt")])
            patches = self._patch_fixture(initial, output, (3,))
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
                recovery.run(config, client, sleep=lambda _: self.fail("prompt rejection retried"))
                self.assertEqual(recovery._attempt_result(3, 1)["status"], "PROMPT_REJECTION")
                self.assertIsNone(recovery._attempt_result(3, 2))
                self.assertEqual(len(calls), 1)

    def test_authentication_and_unsupported_parameter_stop_recovery(self):
        class ProviderError(Exception):
            def __init__(self, status):
                self.status_code = status
                super().__init__(f"Error code: {status} - invalid credentials or unsupported parameter")

        for status in (401, 400):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as temporary:
                initial, output, config = self._fixture(Path(temporary), (3, 4))
                client, calls = self._client([ProviderError(status)])
                patches = self._patch_fixture(initial, output, (3, 4))
                with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
                    with self.assertRaises(recovery.upstream.SystematicFailure):
                        recovery.run(config, client, sleep=lambda _: None)
                    self.assertEqual(recovery._attempt_result(3, 1)["status"], "SYSTEMATIC_STOP")
                    self.assertIsNone(recovery._attempt_result(4, 1))
                    self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
