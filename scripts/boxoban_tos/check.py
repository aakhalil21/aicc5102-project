"""Read-only provenance and source checks; isolated semantic fixtures."""
from __future__ import annotations

import json
from pathlib import Path

from scripts.crossword_tos_paper import runner as prior
from .components import inspect_source
from .generation import OUT,SEEDS,read
from .limits import run


def check_all():
    for seed in SEEDS:
        base=OUT/f"seed_{seed}";checks={};sources={};failure=None
        for i,stage in ((1,"successor"),(2,"goal")):
            response=base/f"{i:02d}_{stage}_response.json"
            source=base/f"{i:02d}_{stage}_source.py"
            if not response.exists() or not source.exists():
                failure=f"{stage} response/source missing";break
            body=read(response)["body"]
            content=body["choices"][0]["message"]["content"]
            extracted=prior.extract_python(content)
            actual=source.read_text(encoding="utf-8")
            if actual!=extracted:raise RuntimeError(f"Seed {seed} {stage} source differs from saved response")
            try:checks[stage]=inspect_source(actual,stage)
            except (SyntaxError,ValueError) as exc:
                failure=f"{stage} unsafe or incompatible: {exc}";break
            sources[stage]=source
        path=base/"component_checks.json"
        if failure:
            candidate={"seed":seed,"status":"NOT_EXECUTABLE","reason":failure,"source_checks":checks}
        else:
            if path.exists():
                candidate=read(path)
                if candidate["source_checks"]!=checks:
                    raise RuntimeError(f"Seed {seed} saved checks have different source hashes")
            else:
                semantic=run({"mode":"semantic","successor_path":str(sources["successor"]),
                              "goal_path":str(sources["goal"])},time_limit_seconds=30,memory_limit_bytes=1<<30)
                candidate={"seed":seed,"status":"EXECUTABLE","source_checks":checks,"semantic":semantic}
        if path.exists():
            if candidate!=read(path) and not (candidate.get("status")=="EXECUTABLE" and read(path).get("source_checks")==checks):
                raise RuntimeError(f"Seed {seed} saved check differs")
        else:
            path.write_text(json.dumps(candidate,indent=2)+"\n",encoding="utf-8")
        print(seed,candidate.get("status","EXECUTABLE"),
              candidate.get("semantic",{}).get("status"),candidate.get("reason",""))


if __name__=="__main__":check_all()
