"""Offline reference and worker-limit checks on synthetic/training cases only."""
from __future__ import annotations

import json
from pathlib import Path
from .components import semantic_check
from .core import reference_successors,reference_goal
from .data import SELECTION
from .limits import run
from .generation import OUT

PATH=OUT/"development_checks.json"


def main():
    if PATH.exists():
        record=json.loads(PATH.read_text(encoding="utf-8"))
        print("Reusing saved development checks",record["status"])
        return
    fixture=semantic_check(reference_successors,reference_goal)
    board=["######","#    #","# @$.#","#    #","######"]
    state_limit=run({"mode":"reference","rows":board,"time_limit_seconds":5,"state_limit":1},
                    time_limit_seconds=5,memory_limit_bytes=1<<30)
    time_limit=run({"mode":"sleep_fixture"},time_limit_seconds=0.2,memory_limit_bytes=1<<30)
    memory_limit=run({"mode":"memory_fixture"},time_limit_seconds=5,memory_limit_bytes=64*1024*1024)
    if fixture["status"]!="PASS" or [x["status"] for x in (state_limit,time_limit,memory_limit)]!=["STATE_LIMIT","TIME_LIMIT","MEMORY_LIMIT"]:
        raise RuntimeError("Reference semantics or worker limits failed development checks")
    sample=json.loads(SELECTION.read_text(encoding="utf-8"))
    training=[]
    for item in sample["development"]:
        result=run({"mode":"reference","rows":item["rows"],"time_limit_seconds":30,
                    "state_limit":100000},time_limit_seconds=30,memory_limit_bytes=1<<30)
        training.append({"id":item["id"],"board_sha256":item["board_sha256"],"result":result})
    record={"status":"PASS","reference_semantic":fixture,"limit_fixtures":{
            "state":state_limit,"wall":time_limit,"memory":memory_limit},
            "three_unfiltered_training_levels":training,
            "limits_frozen_for_evaluation":{"wall_seconds":30,"discovered_states":100000,
                                             "worker_process_memory_bytes":1<<30},
            "note":"Windows Job Object hard memory cap plus process wall timer and in-BFS state cap; reference checks only, held-out boards not searched"}
    PATH.parent.mkdir(parents=True,exist_ok=True)
    PATH.write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    print("Development checks PASS; training outcomes",[(x["id"],x["result"]["status"]) for x in training])


if __name__=="__main__":main()
