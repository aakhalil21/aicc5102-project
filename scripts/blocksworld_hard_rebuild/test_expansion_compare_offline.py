"""Offline test for the GBFS expansion comparison. Reads saved run files only. No search, no model or API calls.

    python -m unittest scripts.blocksworld_hard_rebuild.test_expansion_compare_offline -v
"""
from __future__ import annotations

import csv
import json
import unittest

from . import expansion_compare as ec


class ExpansionCompareTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table, cls.summary = ec.compare()

    def test_counts_and_totals(self):
        s = self.summary
        self.assertEqual(s["common_count"], 83)
        self.assertEqual(len(s["common_problem_ids"]), 83)
        self.assertEqual(s["total_expanded"], {"1": 154260, "2": 4339, "3": 4630, "4": 3655, "5": 438767})
        self.assertEqual(s["denominator_mean_total_attempts_2_4"], 4208)

    def test_ratios(self):
        self.assertEqual(self.summary["ratio_attempt1_vs_2_4"], 36.7)
        self.assertEqual(self.summary["ratio_attempt5_vs_2_4"], 104.3)
        # The paper rounds these to "about 37 and 104 times".
        self.assertEqual(round(self.summary["ratio_attempt1_vs_2_4"]), 37)
        self.assertEqual(round(self.summary["ratio_attempt5_vs_2_4"]), 104)

    def test_table_sums_match_totals(self):
        for a in range(1, 6):
            self.assertEqual(sum(r[f"expanded_attempt{a}"] for r in self.table), self.summary["total_expanded"][str(a)])

    def test_saved_files_match(self):
        """The committed derived files must equal what the script computes now."""
        saved = json.loads(ec.OUT_JSON.read_text(encoding="utf-8"))
        self.assertEqual(saved, json.loads(json.dumps(self.summary)))
        with open(ec.OUT_CSV, encoding="utf-8", newline="") as f:
            rows = [{k: (v if k == "problem_id" else int(v)) for k, v in r.items()} for r in csv.DictReader(f)]
        self.assertEqual(rows, self.table)

    def test_source_hashes(self):
        for a, info in self.summary["sources"].items():
            self.assertEqual(info["sha256"], ec.sha256(ec.ROOT / info["path"]), info["path"])


if __name__ == "__main__":
    unittest.main()
