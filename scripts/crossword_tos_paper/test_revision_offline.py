"""No-network checks of saved initial fidelity and one-shot attempt-5 revision."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import attempt5_revision as revision
import runner
import semantic_audit
from build_transcription import extract
from paper_source import paper_source_or_skip


class SavedFidelity(unittest.TestCase):
    def test_paper_transcription_matches_paper_source(self):
        # Needs the arXiv source file; skipped (not crashed) if it is not there.
        archive = paper_source_or_skip(self)
        published, corrected, prompts = extract(archive)
        self.assertEqual(prompts, runner.PROMPTS)
        self.assertEqual(published, runner.PUBLISHED_SOURCE.read_text(encoding="utf-8"))
        self.assertEqual(corrected, runner.SEARCH_SOURCE.read_text(encoding="utf-8"))

    def test_saved_requests_sources_and_search_match_paper_transcription(self):
        # These checks only use saved files, so they always run.
        for attempt in range(1, 6):
            with self.subTest(attempt=attempt):
                folder = runner.attempt_folder(attempt)
                successor = runner.read_json(folder / "01_successor_request.json")
                goal = runner.read_json(folder / "02_goal_request.json")
                config = {
                    "AZURE_OPENAI_DEPLOYMENT": successor["payload"]["model"],
                    "AZURE_OPENAI_ENDPOINT": successor["endpoint"],
                    "AZURE_OPENAI_API_VERSION": successor["api_version"],
                }
                self.assertEqual(successor, runner.make_request(attempt, "successor", config))
                self.assertEqual(goal, runner.make_request(attempt, "goal", config))
                self.assertEqual([m["role"] for m in goal["payload"]["messages"]],
                                 ["user", "assistant", "user"])
                for prefix in ("01_successor", "02_goal"):
                    text = runner.response_text(attempt, prefix)
                    self.assertEqual((folder / f"{prefix}_source.py").read_text(encoding="utf-8"),
                                     runner.extract_python(text))
                manifest = runner.read_json(folder / "evaluation_manifest.json")
                self.assertEqual(manifest["search_sha256"], runner.sha_bytes(runner.SEARCH_SOURCE.read_bytes()))
                self.assertEqual(manifest["published_dfs_sha256"], runner.sha_bytes(runner.PUBLISHED_SOURCE.read_bytes()))

    def test_all_five_semantic_fixtures(self):
        for attempt in range(1, 6):
            with self.subTest(attempt=attempt):
                result = semantic_audit.audit_initial(attempt)
                self.assertEqual(bool(result["cross_clue_row_example"]), attempt == 5)
                self.assertFalse(result["changes_filled_letter"])
                self.assertFalse(result["mutates_board_or_candidates"])
                self.assertFalse(result["accepts_invalid_goal"])
                self.assertFalse(result["rejects_valid_goal"])
                self.assertFalse(result["rejects_valid_one_cell_completion"])


class RevisionWorkflow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch.object(revision, "FOLDER", Path(self.temp.name) / "revision")
        patcher.start()
        self.addCleanup(patcher.stop)
        source = runner.read_json(runner.attempt_folder(5) / "01_successor_request.json")
        self.config = {
            "AZURE_OPENAI_DEPLOYMENT": source["payload"]["model"],
            "AZURE_OPENAI_ENDPOINT": source["endpoint"],
            "AZURE_OPENAI_API_VERSION": source["api_version"],
        }

    def _client(self, content=None, error=None):
        client = MagicMock()
        if error is not None:
            client.with_options.return_value.chat.completions.with_raw_response.create.side_effect = error
        else:
            body = {"id": "mock", "model": "mock", "choices": [{"index": 0,
                    "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
                    "usage": {"prompt_tokens": 7, "completion_tokens": 11, "total_tokens": 18}}
            raw = MagicMock()
            raw.text = json.dumps(body)
            raw.headers = {"x-request-id": "mock"}
            client.with_options.return_value.chat.completions.with_raw_response.create.return_value = raw
        return client

    def test_one_feedback_call_is_cached_and_uses_original_chain(self):
        source = (runner.attempt_folder(1) / "01_successor_source.py").read_text(encoding="utf-8")
        client = self._client("```python\n" + source + "```")
        self.assertEqual(revision.generate(client, self.config)["status"], "new_response")
        self.assertEqual(revision.generate(client, self.config)["status"], "saved_response")
        self.assertEqual(client.with_options.return_value.chat.completions.with_raw_response.create.call_count, 1)
        payload = client.with_options.return_value.chat.completions.with_raw_response.create.call_args.kwargs
        self.assertEqual(set(payload), {"model", "messages"})
        self.assertEqual([m["role"] for m in payload["messages"]],
                         ["user", "assistant", "user", "assistant", "user"])
        self.assertEqual(payload["messages"][-1]["content"], revision.FEEDBACK)
        self.assertEqual(payload["messages"][-2]["content"], runner.response_text(5, "02_goal"))
        self.assertEqual(revision.costs()["total_recorded_tokens"], 18)
        self.assertEqual(revision.check()["status"], "PASS")

    def test_local_cell_before_feedback_does_not_poison_revision(self):
        self.assertEqual(revision.check()["status"], "NOT_GENERATED")
        self.assertFalse((revision.FOLDER / "02_revision_check.json").exists())

    def test_defective_feedback_reply_is_saved_and_not_evaluated(self):
        source = (runner.attempt_folder(5) / "01_successor_source.py").read_text(encoding="utf-8")
        client = self._client("```python\n" + source + "```")
        revision.generate(client, self.config)
        self.assertEqual(revision.check()["status"], "SEMANTIC_FAILED")
        self.assertEqual(revision.evaluate(None, None, None)["corrected_puzzles_run"], 0)

    def test_unsafe_feedback_reply_is_recorded_without_evaluation(self):
        client = self._client("```python\nimport os\ndef successors(state, horizontal_answers, vertical_answers):\n    return []\n```")
        revision.generate(client, self.config)
        report = revision.check()
        self.assertEqual(report["status"], "UNUSABLE")
        self.assertIn("Unexpected import", report["reason"])
        self.assertTrue((revision.FOLDER / "02_revision_check.json").exists())
        self.assertEqual(revision.evaluate(None, None, None)["corrected_puzzles_run"], 0)

    def test_error_and_ambiguous_request_do_not_retry(self):
        client = self._client(error=TimeoutError("mock timeout"))
        with self.assertRaises(TimeoutError):
            revision.generate(client, self.config)
        self.assertEqual(revision.generate(client, self.config)["status"], "saved_error")
        self.assertEqual(client.with_options.return_value.chat.completions.with_raw_response.create.call_count, 1)
        self.assertEqual(revision.costs()["error_records"], 1)
        revision.FOLDER.joinpath("01_successor_feedback_error.json").unlink()
        with self.assertRaisesRegex(RuntimeError, "ambiguous call"):
            revision.generate(client, self.config)
        self.assertEqual(client.with_options.return_value.chat.completions.with_raw_response.create.call_count, 1)

    def test_corrected_worker_wiring_on_synthetic_puzzle(self):
        """Exercise absolute revision/original paths without rerunning saved IDs."""
        successor = runner.read_json(runner.attempt_folder(1) / "auto_check.json")["selections"][0]
        goal = runner.read_json(runner.attempt_folder(5) / "auto_check.json")["selections"][1]
        successor_path = runner.attempt_folder(1) / successor["source_file"]
        goal_path = runner.attempt_folder(5) / goal["source_file"]
        rows = ["aaaaa", "bbbbb", "ccccc", "ddddd", "eeeee"]
        work = {
            "folder": str(revision.FOLDER),
            "input": {"horizontal_answers": [[word] for word in rows],
                      "vertical_answers": [["abcde"] for _ in range(5)]},
            "selections": [dict(successor, source_file=str(successor_path.resolve())),
                           dict(goal, source_file=str(goal_path.resolve()))],
        }
        with tempfile.TemporaryDirectory() as cwd:
            proc = subprocess.run([sys.executable, str(Path(runner.__file__).resolve()), "_worker"],
                                  input=json.dumps(work), text=True, capture_output=True,
                                  cwd=cwd, timeout=10, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["status"], "GOAL_FOUND")


if __name__ == "__main__":
    unittest.main()
