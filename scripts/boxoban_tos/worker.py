"""One isolated search/check per process; invoked only by local runner."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time
from time import perf_counter

from .components import load_pair, semantic_check
from .core import bfs, from_rows, reference_goal, reference_successors, replay


def execute(payload):
    mode=payload["mode"]
    if mode=="sleep_fixture":
        time.sleep(2)
        return {"status":"FIXTURE_FINISHED"}
    if mode=="memory_fixture":
        b=bytearray(128*1024*1024)
        time.sleep(2)
        return {"status":"FIXTURE_FINISHED","bytes":len(b)}
    if mode=="reference":
        successor,goal=reference_successors,reference_goal
    else:
        successor_source=Path(payload["successor_path"]).read_text(encoding="utf-8")
        goal_source=Path(payload["goal_path"]).read_text(encoding="utf-8")
        successor,goal=load_pair(successor_source,goal_source)
    if mode=="semantic":
        return semantic_check(successor,goal)
    board=from_rows(payload["rows"])
    start=perf_counter()
    result=bfs(board,successor,goal,
               deadline_seconds=payload["time_limit_seconds"],
               state_limit=payload["state_limit"])
    result["search_seconds"]=perf_counter()-start
    start=perf_counter()
    if result["status"]=="GOAL_FOUND":
        valid,final=replay(board,result["actions"])
        result["status"]="VALID_SOLUTION" if valid else "INVALID_SOLUTION"
        result["final_player"]=final[0] if final else None
        result["final_boxes"]=list(final[1]) if final else None
    result["validation_seconds"]=perf_counter()-start
    return result


def main():
    try:
        result=execute(json.loads(sys.stdin.read()))
    except MemoryError:
        result={"status":"MEMORY_LIMIT","error_type":"MemoryError"}
    except Exception as exc:
        result={"status":"COMPONENT_ERROR","error_type":type(exc).__name__,
                "error_message":str(exc)[:500]}
    sys.stdout.write(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":main()
