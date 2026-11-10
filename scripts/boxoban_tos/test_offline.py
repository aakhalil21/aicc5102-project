"""Evidence checks that make no Azure calls or search reruns."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

from .acquire import COMMIT,MANIFEST as FILE_MANIFEST
from .core import from_rows,replay
from .data import AUDIT,SELECTION,board_hash
from .generation import OUT,SEEDS,paths,read,saved


class SavedExperimentTests(unittest.TestCase):
    def test_complete_inventory_and_unique_selection(self):
        inventory=read(AUDIT);files=read(FILE_MANIFEST);selection=read(SELECTION)
        self.assertEqual(inventory["commit"],COMMIT)
        self.assertEqual(inventory["total_levels"],1_504_332)
        self.assertEqual(inventory["file_total"],1_505)
        self.assertEqual(len(files["files"]),1_509)
        self.assertEqual(inventory["duplicate_content_count"],141)
        self.assertEqual(len(selection["development"]),3)
        self.assertEqual(len(selection["evaluation"]),60)
        hashes=[x["board_sha256"] for x in selection["development"]+selection["evaluation"]]
        self.assertEqual(len(hashes),len(set(hashes)))
        for item in selection["evaluation"]:
            self.assertEqual(item["board_sha256"],board_hash(item["rows"]))

    def test_request_seed_and_conversation_identity(self):
        self.assertEqual(sum(paths(seed,stage)[0].exists() for seed in SEEDS for stage in ("successor","goal")),6)
        for seed in SEEDS:
            first=read(paths(seed,"successor")[0]);second=read(paths(seed,"goal")[0])
            first_response=read(paths(seed,"successor")[1])
            for request in (first,second):
                self.assertEqual(request["seed"],seed)
                self.assertEqual(request["payload"]["seed"],seed)
                self.assertEqual(request["payload"]["n"],1)
                self.assertEqual(request["payload"]["max_completion_tokens"],4096)
                self.assertEqual(request["sdk_max_retries"],0)
                self.assertFalse(set(request["payload"])&{"temperature","top_p","reasoning_effort","max_tokens"})
            self.assertEqual(second["payload"]["messages"][1]["content"],
                             first_response["body"]["choices"][0]["message"]["content"])
            self.assertEqual(saved(seed,"successor",first)[0],"response")
            incompatible=dict(first,seed=999)
            with self.assertRaisesRegex(RuntimeError,"differs"):
                saved(seed,"successor",incompatible)

    def test_all_saved_searches_and_solution_replay(self):
        selected={x["id"]:x for x in read(SELECTION)["evaluation"]}
        baseline=None
        for implementation in ("reference","seed_11","seed_22","seed_33"):
            path=OUT/"runs"/f"{implementation}.jsonl"
            rows=[json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows),60)
            self.assertEqual({x["id"] for x in rows},set(selected))
            self.assertEqual(sum(x["status"]=="VALID_SOLUTION" for x in rows),13)
            self.assertEqual(sum(x["status"]=="STATE_LIMIT" for x in rows),47)
            comparison={x["id"]:(x["status"],x.get("expanded"),x.get("generated"),
                                 x.get("discovered"),x.get("actions")) for x in rows}
            if baseline is None:baseline=comparison
            else:self.assertEqual(comparison,baseline)
            for record in rows:
                self.assertEqual(record["board_sha256"],selected[record["id"]]["board_sha256"])
                if record["status"]=="VALID_SOLUTION":
                    self.assertTrue(replay(from_rows(selected[record["id"]]["rows"]),record["actions"])[0])
                elif record["status"]=="STATE_LIMIT":
                    self.assertEqual(record["discovered"],100_000)

    def test_recorded_resource_fixtures(self):
        checks=read(OUT/"development_checks.json")
        self.assertEqual(checks["status"],"PASS")
        self.assertEqual([checks["limit_fixtures"][name]["status"] for name in ("state","wall","memory")],
                         ["STATE_LIMIT","TIME_LIMIT","MEMORY_LIMIT"])
        self.assertEqual(read(OUT/"deadlock_check.json")["reference_deadlock_outcome"]["status"],"SEARCH_EXHAUSTED")


if __name__=="__main__":unittest.main()
