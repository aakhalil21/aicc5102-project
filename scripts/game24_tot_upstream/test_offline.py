"""Deterministic, no-network checks of the pinned search and recording boundary."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.game24_tot_upstream import runner


class FakeResponse:
    def __init__(self, contents, finish_reasons=None):
        finish_reasons = finish_reasons or ["stop"] * len(contents)
        self.choices = [SimpleNamespace(message=SimpleNamespace(content=c), finish_reason=reason) for c, reason in zip(contents, finish_reasons)]
        self.model = "mock-upstream"
        self.usage = SimpleNamespace(prompt_tokens=7, completion_tokens=3 * len(contents), model_dump=lambda mode: {"prompt_tokens": 7, "completion_tokens": 3 * len(contents)})
        self._contents = contents

    def model_dump(self, mode):
        return {"model": self.model, "choices": [{"index": i, "message": {"content": c.message.content}, "finish_reason": c.finish_reason} for i, c in enumerate(self.choices)], "usage": self.usage.model_dump(mode)}


class FakeClient:
    def __init__(self):
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        prompt = kwargs["messages"][0]["content"]
        n = kwargs["n"]
        if n == 3:
            return FakeResponse(["sure", "likely", "unknown"])
        if prompt.startswith("Use numbers and basic arithmetic operations") and "Steps:" in prompt:
            return FakeResponse(["Answer: ((1 - 1) + (4 * 6)) = 24"])
        return FakeResponse(["1 - 1 = 0 (left: 0 4 6)\n4 * 6 = 24 (left: 1 1 24)\n"])


class APITimeoutError(Exception):
    pass


class AuthenticationError(Exception):
    status_code = 401


class BadRequestError(Exception):
    status_code = 400


class FailFirstClient(FakeClient):
    def __init__(self, error=None, response=None):
        super().__init__()
        self.error = error
        self.response = response
        self.failed_once = False

    def create(self, **kwargs):
        if not self.failed_once:
            self.failed_once = True
            self.calls.append(kwargs)
            if self.error is not None:
                raise self.error
            return self.response
        return super().create(**kwargs)


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_results = runner.RESULTS
        runner.RESULTS = Path(self.tmp.name)
        self.config = runner.settings("mock-deployment", "mock-version")

    def tearDown(self):
        runner.RESULTS = self.old_results
        self.tmp.cleanup()

    @contextlib.contextmanager
    def mocked_batch_boundary(self, client):
        with patch.object(runner, "require_compatibility", return_value={"status": "passed"}), patch.object(
            runner, "azure_config", return_value={"AZURE_OPENAI_DEPLOYMENT": "mock-deployment", "AZURE_OPENAI_API_VERSION": "mock-version"}
        ), patch.object(runner, "azure_client", return_value=client):
            yield

    def test_manifest_dataset_and_hashes(self):
        manifest = runner.manifest(self.config)
        self.assertEqual(manifest["upstream_indices"], list(range(900, 1000)))
        self.assertEqual(manifest["project_ids"], list(range(901, 1001)))
        self.assertIn("propose_prompt", manifest["prompt_template_sha256"])
        self.assertIn("value_last_step_prompt", manifest["prompt_template_sha256"])
        self.assertEqual(manifest["token_cap_note"], runner.TOKEN_CAP_NOTE)
        self.assertNotIn("token_parameter", manifest["settings"])
        self.assertNotIn("token_limit", manifest["settings"])

    def test_actual_azure_payload_omits_both_token_limits(self):
        client = FakeClient()
        with patch.object(runner, "azure_config", return_value={"AZURE_OPENAI_DEPLOYMENT": "mock-deployment", "AZURE_OPENAI_API_VERSION": "mock-version"}), patch.object(runner, "azure_client", return_value=client):
            self.assertEqual(runner.compatibility_check(self.config)["status"], "passed")
            runner.run_indices(self.config, [0])
        self.assertGreater(len(client.calls), 2)
        for actual_payload in client.calls:
            self.assertNotIn("max_tokens", actual_payload)
            self.assertNotIn("max_completion_tokens", actual_payload)
            self.assertEqual(actual_payload["temperature"], 0.7)
        request = runner.read_json(next((runner.RESULTS / "pilot/calls").glob("*.request.json")))
        self.assertEqual(request["omitted_settings"], ["max_tokens", "max_completion_tokens"])

    def test_compatibility_is_bound_to_exact_manifest(self):
        client = FakeClient()
        with patch.object(runner, "azure_config", return_value={"AZURE_OPENAI_DEPLOYMENT": "mock-deployment", "AZURE_OPENAI_API_VERSION": "mock-version"}), patch.object(runner, "azure_client", return_value=client):
            runner.compatibility_check(self.config)
        self.assertEqual(runner.require_compatibility(self.config)["status"], "passed")
        path = runner.RESULTS / "compatibility.json"
        saved = runner.read_json(path)
        for changed in ({**saved, "status": "failed"}, {**saved, "manifest_sha256": "stale"}, {**saved, "settings": {**saved["settings"], "max_api_requests_per_puzzle": 299}}):
            runner.atomic_json(path, changed)
            with self.assertRaises(runner.ProtocolError):
                runner.require_compatibility(self.config)
        runner.atomic_json(path, saved)

    def test_omitted_temperature_is_recorded_and_not_sent(self):
        decision = "Azure 400 unsupported_value for 0.7; omit temperature at the API boundary; effective sampling is unverified."
        config = runner.settings("mock-deployment", "mock-version", temperature_policy="omit", compatibility_decision=decision)
        client = FakeClient()
        with patch.object(runner, "azure_config", return_value={"AZURE_OPENAI_DEPLOYMENT": "mock-deployment", "AZURE_OPENAI_API_VERSION": "mock-version"}), patch.object(runner, "azure_client", return_value=client):
            record = runner.compatibility_check(config)
            runner.run_indices(config, [0])
        self.assertEqual(record["status"], "passed")
        self.assertEqual([p["name"] for p in record["probes"]], ["three_samples", "single_sample"])
        self.assertEqual({p["requested"]["n"] for p in record["probes"]}, {1, 3})
        self.assertTrue(all("temperature" not in call and "max_tokens" not in call and "max_completion_tokens" not in call for call in client.calls))
        self.assertEqual(runner.require_compatibility(config)["status"], "passed")

    def test_request_limit_counts_outbound_attempts_across_resume_per_puzzle(self):
        config = {**self.config, "max_api_requests_per_puzzle": 2}
        client = FakeClient()
        first = runner.RecordingTransport(config, client)
        first.start(0)
        first._one("one", 1, None)
        first._one("two", 1, None)
        with self.assertRaisesRegex(runner.BudgetStop, "BUDGET_EXHAUSTED"):
            first._one("three", 1, None)
        self.assertEqual(len(client.calls), 2)
        resumed = runner.RecordingTransport(config, client)
        resumed.start(0)
        resumed._one("one", 1, None)
        resumed._one("two", 1, None)
        with self.assertRaises(runner.BudgetStop):
            resumed._one("three", 1, None)
        self.assertEqual(len(client.calls), 2)
        resumed.start(1)
        resumed._one("another puzzle", 1, None)
        self.assertEqual(len(client.calls), 3)

    def test_budget_exhaustion_marks_puzzle_and_continues(self):
        config = {**self.config, "max_api_requests_per_puzzle": 1}
        client = FakeClient()
        with self.mocked_batch_boundary(client):
            summary, rows = runner.run_indices(config, [0, 1])
        self.assertEqual((summary["planned"], summary["completed"], summary["incomplete"]), (2, 0, 2))
        self.assertEqual([r["failure"] for r in rows], ["BUDGET_EXHAUSTED"] * 2)
        self.assertEqual(len(client.calls), 2)

    def test_timeout_is_operational_failure_and_next_puzzle_continues(self):
        client = FailFirstClient(error=APITimeoutError("timed out"))
        with self.mocked_batch_boundary(client):
            summary, rows = runner.run_indices(self.config, [0, 1])
        self.assertEqual((summary["planned"], summary["completed"], summary["incomplete"]), (2, 1, 1))
        self.assertEqual([r["status"] for r in rows], ["incomplete", "complete"])
        self.assertEqual(runner.read_json(runner.puzzle_folder(0) / "state.json")["reason"], "isolated")
        failure = runner.read_json(next((runner.puzzle_folder(0) / "calls").glob("*.result.json")))
        self.assertEqual((failure["status"], failure["error_type"], failure["classification"]), ("error", "APITimeoutError", "isolated"))
        self.assertEqual(summary["failed_requests"], 1)

    def test_authentication_and_unsupported_parameters_stop_batch(self):
        for label, error in (("auth", AuthenticationError("unauthorized")), ("parameter", BadRequestError("temperature unsupported"))):
            with self.subTest(label=label):
                runner.RESULTS = Path(self.tmp.name) / label
                client = FailFirstClient(error=error)
                with self.mocked_batch_boundary(client), self.assertRaises(runner.SystematicFailure):
                    runner.run_indices(self.config, [0, 1])
                self.assertEqual(len(client.calls), 1)
                self.assertEqual(runner.read_json(runner.puzzle_folder(0) / "state.json")["reason"], "systematic")
                self.assertFalse(runner.puzzle_folder(1).exists())

    def test_empty_and_truncated_responses_are_preserved_and_flagged(self):
        cases = (("empty", FakeResponse([""]), "empty_content:0"), ("truncated", FakeResponse(["partial",], ["length"]), "truncated:0"))
        for label, response, diagnostic in cases:
            with self.subTest(label=label):
                runner.RESULTS = Path(self.tmp.name) / label
                client = FailFirstClient(response=response)
                with self.mocked_batch_boundary(client):
                    summary, rows = runner.run_indices(self.config, [0, 1])
                self.assertEqual((summary["completed"], summary["incomplete"], summary["response_diagnostic_calls"]), (1, 1, 1))
                self.assertEqual([r["status"] for r in rows], ["incomplete", "complete"])
                self.assertEqual(runner.read_json(runner.puzzle_folder(0) / "state.json")["reason"], "response_diagnostic")
                saved = runner.read_json(next((runner.puzzle_folder(0) / "calls").glob("*.result.json")))
                self.assertIn(diagnostic, saved["diagnostics"])
                self.assertEqual(saved["samples"][0]["content"], response.choices[0].message.content)
                self.assertEqual(saved["raw_response"]["choices"][0]["finish_reason"], response.choices[0].finish_reason)
                calls_before = len(client.calls)
                replay = runner.RecordingTransport(self.config, client)
                replay.start(0)
                original_request = runner.read_json(next((runner.puzzle_folder(0) / "calls").glob("*.request.json")))
                with self.assertRaises(runner.ResponseDiagnosticFailure):
                    replay._one(original_request["prompt"], 1, None)
                self.assertEqual(len(client.calls), calls_before)

    def test_upstream_parser_scoring_and_switching(self):
        bfs, task = runner.install_upstream(lambda *a, **k: [])
        x = "1 1 4 6"
        self.assertIn("Possible next steps", task.propose_prompt_wrap(x, "x (left: 2 4 6)\n"))
        self.assertIn("Steps:", task.propose_prompt_wrap(x, "x (left: 24)\n"))
        self.assertIn("Possible next steps", task.propose_prompt_wrap(x, "x (left: 2 4 6)\n"))
        self.assertEqual(task.value_outputs_unwrap(x, "x (left: 24)\n", ["sure", "likely", "unknown"]), 21)
        self.assertEqual(task.value_outputs_unwrap(x, "x (left: 24)\n", ["Sure", "unknown", "bad"]), 0)
        self.assertEqual(task.value_outputs_unwrap(x, "a\nb\nc\nd", ["sure"]), 0)
        self.assertEqual(task.test_output(0, "Answer: (1 - 1) + (4 * 6) = 24")["r"], 1)
        self.assertEqual(task.test_output(0, "Answer: malformed")["r"], 0)
        self.assertFalse(runner.secondary_exact_audit("Answer: (1 + 1) + (4 * 6) = 24", [1, 1, 4, 6]))
        self.assertEqual(task.steps, 4)
        self.assertEqual(task.stops, ["\n"] * 4)
        bfs.gpt = lambda prompt, n, stop: ["sure", "likely", "unknown"]
        candidates = ["x (left: 24)\n", "x (left: 24)\n", "y (left: 1 2)\n"]
        self.assertEqual(bfs.get_values(task, x, candidates, 3), [21, 0, 21])
        self.assertEqual(sorted(range(3), key=lambda i: [21, 0, 21][i], reverse=True), [0, 2, 1])
        bfs.gpt = lambda prompt, n, stop: ["first\nsecond\n"]
        self.assertEqual(bfs.get_proposals(task, x, ""), ["first\n", "second\n", "\n"])

    def test_adapter_matches_upstream_and_replays_across_puzzles(self):
        direct_calls = []
        fake = FakeClient()

        def direct_gpt(prompt, model="gpt-4", temperature=0.7, max_tokens=1000, n=1, stop=None):
            direct_calls.append((prompt, model, temperature, max_tokens, n, stop))
            response = fake.create(**runner.api_kwargs(self.config, prompt, n, stop))
            return [c.message.content for c in response.choices]

        bfs, direct_task = runner.install_upstream(direct_gpt)
        direct_task.data[1] = direct_task.data[0]
        args = runner.upstream_args(self.config)
        direct_outputs = []
        for index in (0, 1):
            bfs.gpt = direct_gpt
            with contextlib.redirect_stdout(io.StringIO()):
                direct_outputs.append(bfs.solve(args, direct_task, index, to_print=False))
            if index == 0:
                first_puzzle_calls = len(direct_calls)
        self.assertLess(len(direct_calls) - first_puzzle_calls, first_puzzle_calls)

        adapted_client = FakeClient()
        transport = runner.RecordingTransport(self.config, adapted_client)
        bfs, adapted_task = runner.install_upstream(transport)
        adapted_task.data[1] = adapted_task.data[0]
        adapted_outputs = []
        for index in (0, 1):
            transport.start(index)
            bfs.gpt = transport
            with contextlib.redirect_stdout(io.StringIO()):
                adapted_outputs.append(bfs.solve(args, adapted_task, index, to_print=False))
        self.assertEqual(direct_outputs, adapted_outputs)
        self.assertEqual([(c["messages"][0]["content"], c["model"], c.get("temperature"), 1000, c["n"], c["stop"]) for c in adapted_client.calls], direct_calls)
        self.assertEqual(len(adapted_client.calls), len(direct_calls))
        self.assertTrue(any(c["n"] == 3 for c in adapted_client.calls))
        self.assertTrue(any(c["n"] == 1 for c in adapted_client.calls))
        self.assertEqual([adapted_task.test_output(i, y) for i, (ys, _) in enumerate(adapted_outputs) for y in ys], [direct_task.test_output(i, y) for i, (ys, _) in enumerate(direct_outputs) for y in ys])

        replay = runner.RecordingTransport(self.config, client=None)
        bfs, replay_task = runner.install_upstream(replay)
        replay_task.data[1] = replay_task.data[0]
        replay_outputs = []
        for index in (0, 1):
            replay.start(index)
            bfs.gpt = replay
            with contextlib.redirect_stdout(io.StringIO()):
                replay_outputs.append(bfs.solve(args, replay_task, index, to_print=False))
        self.assertEqual(adapted_outputs, replay_outputs)
        self.assertEqual(adapted_task.value_cache, replay_task.value_cache)
        self.assertEqual(len(adapted_client.calls), len(list(Path(self.tmp.name).rglob("*.result.json"))))

    def test_resume_preserves_samples_and_budget_stop(self):
        client = FakeClient()
        config = {**self.config, "max_api_requests_per_puzzle": 2}
        transport = runner.RecordingTransport(config, client)
        bfs, task = runner.install_upstream(transport)
        args = runner.upstream_args(self.config)
        transport.start(0)
        bfs.gpt = transport
        with self.assertRaises(runner.BudgetStop), contextlib.redirect_stdout(io.StringIO()):
            bfs.solve(args, task, 0, to_print=False)
        self.assertEqual(transport.live_requests, 2)
        resumed = runner.RecordingTransport(config, client)
        bfs, task = runner.install_upstream(resumed)
        resumed.start(0)
        bfs.gpt = resumed
        with self.assertRaises(runner.BudgetStop), contextlib.redirect_stdout(io.StringIO()):
            bfs.solve(args, task, 0, to_print=False)
        self.assertEqual(len(client.calls), 2)
        self.assertTrue(any("sample_index" in s for p in Path(self.tmp.name).rglob("*.result.json") for s in runner.read_json(p)["samples"]))

    def test_puzzle_checkpoint_and_original_metric_aggregation(self):
        old_compat = runner.require_compatibility
        old_azure_config = runner.azure_config
        old_azure_client = runner.azure_client
        first_client = FakeClient()
        try:
            runner.require_compatibility = lambda config: {"status": "passed"}
            runner.azure_config = lambda: {"AZURE_OPENAI_DEPLOYMENT": "mock-deployment", "AZURE_OPENAI_API_VERSION": "mock-version"}
            runner.azure_client = lambda values: first_client
            summary, rows = runner.run_indices(self.config, [0], live=True)
            self.assertEqual(summary["completed"], 1)
            self.assertEqual(summary["incomplete"], 0)
            self.assertEqual(summary["upstream_any_over_completed"], rows[0]["upstream_any"])
            self.assertTrue((runner.puzzle_folder(0) / "result.json").exists())
            self.assertFalse(runner.read_json(runner.puzzle_folder(0) / "result.json")["upstream_any"])
            count = len(first_client.calls)
            second_client = FakeClient()
            runner.azure_client = lambda values: second_client
            replay_summary, _ = runner.run_indices(self.config, [0], live=True)
            self.assertEqual(replay_summary["requests_sent"], count)
            self.assertEqual(second_client.calls, [])
        finally:
            runner.require_compatibility = old_compat
            runner.azure_config = old_azure_config
            runner.azure_client = old_azure_client

    def test_ambiguous_request_is_not_resent(self):
        client = FakeClient()
        transport = runner.RecordingTransport(self.config, client)
        transport.start(0)
        transport._one("probe", 1, None)
        result_path = next(Path(self.tmp.name).rglob("*.result.json"))
        result_path.unlink()
        replay = runner.RecordingTransport(self.config, client)
        replay.start(0)
        with self.assertRaises(runner.RecordedFailure):
            replay._one("probe", 1, None)
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(runner.classify_error(SimpleNamespace(status_code=400, __str__=lambda: "bad request")), "systematic")


if __name__ == "__main__":
    unittest.main()
