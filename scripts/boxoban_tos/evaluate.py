"""Sequential, append-only 60-puzzle reference and seeded ToS evaluation."""
from __future__ import annotations

from collections import Counter,defaultdict
import hashlib
import json
import os
from pathlib import Path
from statistics import mean,stdev,median

from .data import SELECTION,board_hash
from .generation import OUT,MANIFEST,SEEDS,canonical,freeze,read
from .limits import run

RUNS=OUT/"runs"
ORDER=("reference",)+(tuple(f"seed_{s}" for s in SEEDS))
STATUSES={"VALID_SOLUTION","INVALID_SOLUTION","SEARCH_EXHAUSTED","TIME_LIMIT","STATE_LIMIT","MEMORY_LIMIT","COMPONENT_ERROR"}


def source_hash(implementation):
    if implementation=="reference":return read(MANIFEST)["source_hashes"]["core.py"]
    seed=int(implementation.split("_")[1]);d=OUT/f"seed_{seed}"
    h=hashlib.sha256()
    for stage in ("01_successor_source.py","02_goal_source.py"):
        h.update((d/stage).read_bytes())
    return h.hexdigest()


def prior_records(path):
    records={}
    if not path.exists():return records
    with path.open(encoding="utf-8") as f:
        for number,line in enumerate(f,1):
            try:record=json.loads(line)
            except json.JSONDecodeError as exc:raise RuntimeError(f"Incomplete result line {number} in {path}; no automatic retry") from exc
            if record["id"] in records:raise RuntimeError(f"Duplicate saved result {record['id']}")
            records[record["id"]]=record
    return records


def evaluate():
    freeze()
    selected=read(SELECTION)["evaluation"]
    if len(selected)!=60:raise RuntimeError("Frozen initial evaluation is not 60 levels")
    if len({x["board_sha256"] for x in selected})!=60:raise RuntimeError("Frozen evaluation contains duplicate boards")
    manifest_hash=hashlib.sha256(canonical(read(MANIFEST))).hexdigest()
    RUNS.mkdir(parents=True,exist_ok=True)
    for implementation in ORDER:
        if implementation!="reference":
            check_path=OUT/implementation/"component_checks.json"
            if not check_path.exists():
                print(implementation,"GENERATION_FAILED: no component check",flush=True);continue
            check=read(check_path)
            if (check.get("status")=="NOT_EXECUTABLE" or
                set(check.get("source_checks",{}))!={"successor","goal"} or
                not all(x.get("source_safe") for x in check["source_checks"].values())):
                print(implementation,"NOT_EXECUTABLE: source safety/interface failed",flush=True);continue
        src_hash=source_hash(implementation)
        path=RUNS/f"{implementation}.jsonl"
        saved=prior_records(path)
        print(implementation,"saved",len(saved),"of",len(selected),flush=True)
        for index,item in enumerate(selected):
            if board_hash(item["rows"])!=item["board_sha256"]:raise RuntimeError(f"Frozen board hash drift: {item['id']}")
            if item["id"] in saved:
                record=saved[item["id"]]
                if record["manifest_sha256"]!=manifest_hash or record["source_sha256"]!=src_hash or record["board_sha256"]!=item["board_sha256"]:
                    raise RuntimeError(f"Saved outcome has incompatible provenance: {item['id']}")
                continue
            payload={"mode":"reference" if implementation=="reference" else "generated",
                     "rows":item["rows"],"time_limit_seconds":30,"state_limit":100000}
            if implementation!="reference":
                base=OUT/implementation
                payload.update(successor_path=str(base/"01_successor_source.py"),
                               goal_path=str(base/"02_goal_source.py"))
            result=run(payload,time_limit_seconds=30,memory_limit_bytes=1<<30)
            if result["status"] not in STATUSES:raise RuntimeError(f"Unexpected worker status: {result['status']}")
            record={"implementation":implementation,"id":item["id"],"group":item["group"],
                    "split":item["split"],"board_sha256":item["board_sha256"],
                    "manifest_sha256":manifest_hash,"source_sha256":src_hash,**result}
            with path.open("a",encoding="utf-8") as f:
                f.write(json.dumps(record,separators=(",",":"),ensure_ascii=False)+"\n")
                f.flush();os.fsync(f.fileno())
            if index%5==0 or result["status"] not in ("VALID_SOLUTION","STATE_LIMIT"):
                print(implementation,index+1,item["group"],result["status"],
                      result.get("discovered"),round(result["worker_wall_seconds"],2),flush=True)
    print("Initial evaluation records complete",flush=True)


if __name__=="__main__":evaluate()
