"""Offline provenance, replay and resume checks for the 500k follow-up."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from .core import from_rows, replay
from .data import SELECTION
from .evaluate import ORDER, prior_records
from .generation import OUT as BASE, read
from . import state_budget as comparison


class StateBudgetTests(unittest.TestCase):
    def test_only_discovered_state_limit_changed(self):
        config = comparison.prepare()
        before, after = config["original_limits"], config["new_limits"]
        self.assertEqual(before["discovered_states"], 100_000)
        self.assertEqual(after["discovered_states"], 500_000)
        self.assertEqual({k: v for k, v in before.items() if k != "discovered_states"},
                         {k: v for k, v in after.items() if k != "discovered_states"})
        self.assertEqual(config["ordered_ids"], [x["id"] for x in read(SELECTION)["evaluation"]])
        self.assertEqual(len(config["ordered_board_sha256"]), 60)
        with patch.object(comparison, "NEW_STATE_LIMIT", 500_001):
            with self.assertRaisesRegex(RuntimeError, "manifest differs"):
                comparison.prepare()

    def test_all_new_results_and_independent_replay(self):
        selected = {x["id"]: x for x in read(SELECTION)["evaluation"]}
        config = comparison.prepare()
        for implementation in ORDER:
            records = prior_records(comparison.RUNS / f"{implementation}.jsonl")
            self.assertEqual(set(records), set(selected))
            self.assertEqual(len(records), 60)
            for puzzle_id, record in records.items():
                self.assertEqual(record["board_sha256"], selected[puzzle_id]["board_sha256"])
                self.assertEqual(record["source_sha256"], config["source_sha256"][implementation])
                if record["status"] == "VALID_SOLUTION":
                    self.assertTrue(replay(from_rows(selected[puzzle_id]["rows"]), record["actions"])[0])
                if record["status"] == "STATE_LIMIT":
                    self.assertEqual(record["discovered"], 500_000)
        self.assertEqual(comparison.validate_saved_solutions(),
                         sum(sum(r["status"] == "VALID_SOLUTION" for r in prior_records(comparison.RUNS / f"{i}.jsonl").values()) for i in ORDER))

    def test_baseline_records_unchanged_and_paired_table(self):
        config = comparison.prepare()
        for implementation in ORDER:
            path = BASE / "runs" / f"{implementation}.jsonl"
            self.assertEqual(comparison.sha_file(path), config["baseline_run_sha256"][implementation])
        with (comparison.OUT / "paired_puzzles.csv").open(newline="", encoding="utf-8") as f:
            table = list(csv.DictReader(f))
        self.assertEqual(len(table), 240)
        self.assertEqual(len({(r["implementation"], r["id"]) for r in table}), 240)
        for row in table:
            old = prior_records(BASE / "runs" / f"{row['implementation']}.jsonl")[row["id"]]
            new = prior_records(comparison.RUNS / f"{row['implementation']}.jsonl")[row["id"]]
            self.assertEqual((row["baseline_status"], row["new_status"]), (old["status"], new["status"]))

    def test_resume_reuses_every_saved_outcome(self):
        with patch.object(comparison, "run", side_effect=AssertionError("search rerun")):
            comparison.evaluate()


if __name__ == "__main__":
    unittest.main()
