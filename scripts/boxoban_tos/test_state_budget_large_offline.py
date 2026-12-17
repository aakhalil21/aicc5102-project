"""Offline provenance, replay, resume and summary checks for the 1M / 3M follow-up. No search is run."""
from __future__ import annotations

import csv
import json
import unittest
from unittest.mock import patch

from .core import from_rows, replay
from .data import SELECTION
from .evaluate import ORDER, prior_records
from .generation import read
from . import state_budget as followup_500k
from . import state_budget_large as large
from . import state_budget_large_summary as summary


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def as_saved(rows):
    """CSV round-trip form of in-memory rows, for comparing with the saved tables."""
    return [{k: "" if v is None else str(v) for k, v in row.items()} for row in rows]


class LargeStateBudgetTests(unittest.TestCase):
    def test_manifests_and_limits(self):
        configs = large.prepare()
        selected = read(SELECTION)["evaluation"]
        saved_500k = read(followup_500k.MANIFEST)
        self.assertEqual(set(configs), set(large.BUDGETS))
        for budget, config in configs.items():
            self.assertEqual(config["limits"]["discovered_states"], budget)
            self.assertEqual(config["limits"]["wall_seconds"], 900)
            self.assertEqual(config["limits"]["worker_process_memory_bytes"],
                             min(8 << 30, config["physical_ram_bytes"] // 2))
            self.assertEqual(config["design"], large.DESIGN)
            self.assertEqual(config["ordered_ids"], [x["id"] for x in selected])
            for field in ("ordered_ids", "ordered_board_sha256", "source_sha256", "selection_sha256",
                          "baseline_run_sha256", "search_source_sha256"):
                self.assertEqual(config[field], saved_500k[field], field)
            self.assertEqual(config["followup_500k_manifest_sha256"], large.sha_file(followup_500k.MANIFEST))
            for implementation in ORDER:
                self.assertEqual(config["followup_500k_run_sha256"][implementation],
                                 large.sha_file(followup_500k.RUNS / f"{implementation}.jsonl"))
        env = read(large.ENVIRONMENT)
        for key in ("os", "cpu_model", "physical_cores", "logical_cpus", "physical_ram_bytes", "python"):
            self.assertIn(key, env)

    def test_changed_configuration_is_refused(self):
        with patch.object(large, "WALL_SECONDS", 901):
            with self.assertRaisesRegex(RuntimeError, "manifest differs"):
                large.prepare()
        with patch.object(large, "MEMORY_CAP_CEILING", 4 << 30):
            with self.assertRaisesRegex(RuntimeError, "manifest differs"):
                large.prepare()

    def test_500k_run_hash_mismatch_is_refused(self):
        real = large.sha_file
        target = followup_500k.RUNS / "seed_22.jsonl"
        with patch.object(large, "sha_file", lambda p: "0" * 64 if p == target else real(p)):
            with self.assertRaisesRegex(RuntimeError, "manifest differs"):
                large.prepare()

    def test_500k_record_provenance_mismatch_is_refused(self):
        real = large.prior_records

        def tampered(path):
            records = real(path)
            if path == followup_500k.RUNS / "seed_11.jsonl":
                first = next(iter(records))
                records[first] = {**records[first], "board_sha256": "0" * 64}
            return records
        with patch.object(large, "prior_records", tampered):
            with self.assertRaisesRegex(RuntimeError, "500k provenance mismatch"):
                large.prepare()

    def test_api_guard_fails_loudly(self):
        large.install_no_api_guard()
        from scripts.game24_tot_upstream import runner as azure
        with self.assertRaises(large.AzureCallBlocked):
            azure.azure_client({})
        with self.assertRaises(large.AzureCallBlocked):
            __import__("openai")

    def test_all_records_complete_and_replay(self):
        selected = {x["id"]: x for x in read(SELECTION)["evaluation"]}
        configs = large.prepare()
        for budget, config in configs.items():
            manifest_hash = large.sha_obj(config)
            valid = 0
            for implementation in ORDER:
                records = prior_records(large.runs_dir(budget) / f"{implementation}.jsonl")
                self.assertEqual(set(records), set(selected))
                for puzzle_id, record in records.items():
                    self.assertEqual(record["manifest_sha256"], manifest_hash)
                    self.assertEqual(record["board_sha256"], selected[puzzle_id]["board_sha256"])
                    self.assertEqual(record["source_sha256"], config["source_sha256"][implementation])
                    if record["status"] == "VALID_SOLUTION":
                        self.assertTrue(replay(from_rows(selected[puzzle_id]["rows"]), record["actions"])[0])
                        self.assertEqual(record["solution_length"], len(record["actions"]))
                        self.assertLessEqual(record["discovered"], budget)
                        valid += 1
                    if record["status"] == "STATE_LIMIT":
                        self.assertEqual(record["discovered"], budget)
            self.assertEqual(large.validate_saved_solutions(budget), valid)

    def test_resume_reuses_every_saved_outcome(self):
        with patch.object(large, "run", side_effect=AssertionError("search rerun")):
            large.evaluate()

    def test_summary_tables_match_saved_records(self):
        selected, data, limits = summary.load_saved()
        sweep, paired, compare = summary.build_tables(selected, data, limits)
        self.assertEqual(len(sweep), 16)
        self.assertEqual(len(paired), 240)
        self.assertEqual(len(compare), 6)
        self.assertEqual(as_saved(sweep), read_csv(large.OUT / "budget_sweep.csv"))
        self.assertEqual(as_saved(paired), read_csv(large.OUT / "paired_puzzles_large.csv"))
        self.assertEqual(as_saved(compare), read_csv(large.OUT / "reference_vs_generated_large.csv"))
        for row in sweep:
            records = data[row["budget"]][row["implementation"]].values()
            self.assertEqual(row["solved"], sum(r["status"] == "VALID_SOLUTION" for r in records))
            self.assertEqual(row["solved"], sum(row[f"solved_{g}"] for g in summary.GROUPS))
        # Earlier budgets read from the earlier folders agree with their own saved summaries.
        for row in sweep:
            if row["budget"] == "100k":
                self.assertEqual(row["solved"], 13)
            if row["budget"] == "500k":
                self.assertEqual(row["solved"], 38)
        aggregate = json.loads((large.OUT / "aggregate.json").read_text(encoding="utf-8"))
        self.assertEqual(aggregate["api_calls"], 0)
        self.assertTrue((large.OUT / "success_by_budget_large.png").stat().st_size > 0)


if __name__ == "__main__":
    unittest.main()
