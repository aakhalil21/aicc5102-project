"""Frozen Boxoban ToS prompts and six-call, replay-safe Azure generation."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from time import perf_counter
from datetime import datetime,timezone

from scripts.game24_tot_upstream import runner as azure
from scripts.crossword_tos_paper import runner as prior
from .acquire import ROOT, COMMIT, MANIFEST as FILE_MANIFEST
from .data import AUDIT, SELECTION

OUT=ROOT/"results/boxoban/tos_seeded_v1"
MANIFEST=OUT/"manifest.json"
SEEDS=(11,22,33)
SUCCESSOR_PROMPT=(
    "Boxoban is a Sokoban box-pushing planning task. Generate a reusable successor-state function in Python, not a solver for a particular puzzle. "
    "A board has fixed width and height, fixed walls and targets represented as sets of integer cell indices r*width+c, and a dynamic state (player, boxes), where player is one integer cell index and boxes is a sorted tuple of integer cell indices. "
    "An action is exactly one player step in U, D, L, R order; it may push one adjacent box into the next free cell. No pulling. Walls and targets never change. "
    "Write def successors(state, walls, targets, width, height): returning a list of (action, new_state) pairs. "
    "Include every legal one-step action exactly once in U, D, L, R order. Do not add heuristic deadlock pruning, macro pushes, an external solver, or a complete search routine. "
    "Handle board boundaries, walls, boxes, and blocked pushes. Preserve the inputs. Provide only Python code."
)
GOAL_PROMPT=(
    "Provide only Python code for def is_goal(state, targets): returning a bool. "
    "A goal state has every box on a target. This is a reusable goal test, not a solution for a particular board."
)


def digest(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def read(path):return json.loads(path.read_text(encoding="utf-8"))
def save_new(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf-8") as f:
        if isinstance(content,(dict,list)):json.dump(content,f,indent=2,ensure_ascii=False)
        else:f.write(content)
        f.write("\n")


def frozen_manifest(values):
    sources={name:digest((ROOT/f"scripts/boxoban_tos/{name}").read_bytes()) for name in
             ("core.py","components.py","worker.py","limits.py","data.py")}
    return {"experiment":"boxoban-tos-seeded-v1","research_question":"Does ToS transfer to planning problems with irreversible actions and deadlocks, and how does performance change across Boxoban groups?",
            "source_url":"https://github.com/google-deepmind/boxoban-levels","dataset_commit":COMMIT,
            "file_manifest_sha256":digest(FILE_MANIFEST.read_bytes()),"audit_sha256":digest(AUDIT.read_bytes()),
            "selection_sha256":digest(SELECTION.read_bytes()),
            "development_checks_sha256":digest((OUT/"development_checks.json").read_bytes()),
            "deadlock_check_sha256":digest((OUT/"deadlock_check.json").read_bytes()),
            "development_count":3,"evaluation_count":60,
            "source_hashes":sources,"successor_prompt":SUCCESSOR_PROMPT,"successor_prompt_sha256":digest(SUCCESSOR_PROMPT.encode()),
            "goal_prompt":GOAL_PROMPT,"goal_prompt_sha256":digest(GOAL_PROMPT.encode()),
            "prompt_status":"New domain-adapted prompts following the reusable successor then goal conversation structure; not published Sokoban prompts",
            "state":"Static walls/targets; dynamic (player integer, sorted boxes tuple); index=r*width+c; U,D,L,R one-step actions",
            "azure_deployment":values["AZURE_OPENAI_DEPLOYMENT"],"azure_api_version":values["AZURE_OPENAI_API_VERSION"],
            "azure_endpoint_sha256":digest(values["AZURE_OPENAI_ENDPOINT"].encode()),
            "seeds":list(SEEDS),"request_settings":{"n":1,"max_completion_tokens":4096,"temperature":"omitted","top_p":"omitted","reasoning_effort":"omitted","sdk_retries":0,"timeout_seconds":120},
            "max_initial_attempts":6,"generation_policy":"one successor then same-seed goal turn; no feedback, repair, automatic retry or ambiguous-request resend; failed calls count; auth and unsupported parameter errors stop",
            "search":"FIFO BFS, U/D/L/R action order, visited on discovery, first goal; generated ordinary moves only",
            "limits":{"wall_seconds":30,"discovered_states":100000,"worker_process_memory_bytes":1073741824},
            "validation":"Independent action replay from original board using reference rules; final reference goal required",
            "timing":"One sequential local pass; worker search time and external wall time recorded separately; censored limits excluded from completion-time means",
            "seed_caveat":"Provider accepted seed in a separate compatibility probe; deterministic replay/internal enforcement not guaranteed"}


def freeze():
    try:
        values=azure.azure_config()
    except (ValueError,ImportError):
        # Offline replay without the private .env: check every manifest field that can be
        # recomputed from the repo. The three Azure fields cannot be recomputed without .env,
        # so they are taken from the saved manifest (said clearly below). Paid generation
        # still needs the full .env (generate() fails on the missing values).
        if not MANIFEST.exists():raise
        saved=read(MANIFEST)
        expected=frozen_manifest({"AZURE_OPENAI_DEPLOYMENT":saved["azure_deployment"],
                                  "AZURE_OPENAI_API_VERSION":saved["azure_api_version"],"AZURE_OPENAI_ENDPOINT":""})
        expected["azure_endpoint_sha256"]=saved["azure_endpoint_sha256"]
        if saved!=expected:raise RuntimeError("Boxoban manifest drift; preserve records and use a new version")
        print("Offline: manifest checked without .env (all fields except the 3 Azure settings, which come from the saved manifest).")
        return None
    expected=frozen_manifest(values)
    if MANIFEST.exists():
        if read(MANIFEST)!=expected:raise RuntimeError("Boxoban manifest drift; preserve records and use a new version")
    else:
        if OUT.exists() and any(p.name not in ("selection.json","development_checks.json","deadlock_check.json") for p in OUT.iterdir()):
            raise RuntimeError("Boxoban results directory contains records without manifest")
        save_new(MANIFEST,expected)
    return values


def paths(seed,stage):
    base=OUT/f"seed_{seed}"
    prefix="01_successor" if stage=="successor" else "02_goal"
    return tuple(base/f"{prefix}_{suffix}" for suffix in ("request.json","response.json","error.json","raw_response.txt","source.py"))


def request(seed,stage,values):
    messages=[{"role":"user","content":SUCCESSOR_PROMPT}]
    if stage=="goal":
        prior_record=saved(seed,"successor",request(seed,"successor",values))
        if not prior_record or prior_record[0]!="response":raise RuntimeError("No saved usable successor for dependent goal")
        content=usable(prior_record[1])
        if content is None:raise RuntimeError("Saved successor is unusable; goal skipped")
        messages += [{"role":"assistant","content":content},{"role":"user","content":GOAL_PROMPT}]
    payload={"model":values["AZURE_OPENAI_DEPLOYMENT"],"messages":messages,
             "seed":seed,"n":1,"max_completion_tokens":4096}
    return {"experiment":"boxoban-tos-seeded-v1","seed":seed,"stage":stage,
            "manifest_sha256":digest(canonical(read(MANIFEST))),
            "api_version":values["AZURE_OPENAI_API_VERSION"],
            "endpoint_sha256":digest(values["AZURE_OPENAI_ENDPOINT"].encode()),
            "payload":payload,"sdk_timeout_seconds":120,"sdk_max_retries":0,
            "omitted_parameters":["temperature","top_p","reasoning_effort","max_tokens"]}


def saved(seed,stage,expected):
    req,resp,err,raw,source=paths(seed,stage)
    if not req.exists():
        if any(p.exists() for p in (resp,err,raw,source)):raise RuntimeError("Outcome without request; no resend")
        return None
    if read(req)!=expected:raise RuntimeError("Saved request differs in seed, conversation or settings")
    if resp.exists() and err.exists():raise RuntimeError("Response and error both saved")
    if resp.exists():
        record=read(resp)
        if record["request_sha256"]!=digest(canonical(expected)) or not raw.exists() or record["raw_sha256"]!=digest(raw.read_bytes()):
            # Raw check unchanged; the extra labels only explain the failure.
            from scripts.hash_compare import compare_file, describe
            raise RuntimeError(f"Saved response provenance invalid ({raw.name}: {describe(compare_file(raw, record['raw_sha256']))})")
        return "response",record
    if err.exists():
        record=read(err)
        if record["request_sha256"]!=digest(canonical(expected)):raise RuntimeError("Saved error provenance invalid")
        return "error",record
    raise RuntimeError("Ambiguous saved request without outcome; no resend")


def usable(record):
    choices=record["body"].get("choices",[])
    if len(choices)!=1 or choices[0].get("index")!=0 or choices[0].get("finish_reason")!="stop":return None
    content=(choices[0].get("message") or {}).get("content")
    if not isinstance(content,str) or not content.strip():return None
    try:prior.extract_python(content)
    except (SyntaxError,ValueError):return None
    return content


def attempts():return sum(paths(seed,stage)[0].exists() for seed in SEEDS for stage in ("successor","goal"))


def stop_error(record):
    d=record["details"];s=d.get("status");c=(d.get("code") or "").lower();m=(d.get("message") or "").lower()
    return s in (401,403) or d.get("type") in ("AuthenticationError","PermissionDeniedError") or "unsupported" in c+m or "not supported" in m or "unknown parameter" in m


def call(seed,stage,values,client):
    expected=request(seed,stage,values)
    reused=saved(seed,stage,expected)
    if reused:return reused
    if attempts()>=6:raise RuntimeError("Six-attempt generation budget exhausted")
    req,resp,err,raw,source=paths(seed,stage)
    save_new(req,expected)
    start=perf_counter()
    try:
        response=client.with_options(max_retries=0,timeout=120).chat.completions.with_raw_response.create(**expected["payload"])
        body_text=response.text if isinstance(response.text,str) else response.text()
        body_text=body_text.replace(values["AZURE_OPENAI_API_KEY"],"[REDACTED]")
        raw.write_text(body_text,encoding="utf-8")
        body=json.loads(body_text)
        record={"request_sha256":digest(canonical(expected)),"raw_sha256":digest(raw.read_bytes()),
                "duration_seconds":perf_counter()-start,"returned_model":body.get("model"),
                "system_fingerprint":body.get("system_fingerprint"),"finish_reasons":[x.get("finish_reason") for x in body.get("choices",[])],
                "usage":body.get("usage"),"body":body,"saved_utc":datetime.now(timezone.utc).isoformat()}
        save_new(resp,record)
        if (content:=usable(record)) is not None:
            source.write_text(prior.extract_python(content),encoding="utf-8")
        return "response",record
    except Exception as exc:
        if not raw.exists() and not resp.exists():
            body=getattr(exc,"body",None);provider=body.get("error",body) if isinstance(body,dict) else {}
            provider=provider if isinstance(provider,dict) else {}
            key=values["AZURE_OPENAI_API_KEY"]
            clean=lambda x:str(x).replace(key,"[REDACTED]") if x is not None else None
            record={"request_sha256":digest(canonical(expected)),"duration_seconds":perf_counter()-start,
                    "details":{"type":type(exc).__name__,"status":getattr(exc,"status_code",None),
                               "code":clean(provider.get("code")),"message":clean(provider.get("message") or str(exc))},
                    "usage":None,"saved_utc":datetime.now(timezone.utc).isoformat()}
            save_new(err,record)
            return "error",record
        raise


def generate():
    values=freeze();client=azure.azure_client(values)
    for seed in SEEDS:
        for stage in ("successor","goal"):
            kind,record=call(seed,stage,values,client)
            print(seed,stage,kind,"finish",record.get("finish_reasons"),"tokens",(record.get("usage") or {}).get("total_tokens"),flush=True)
            if kind=="error":
                if stop_error(record):raise RuntimeError("Authentication/unsupported parameter stopped generation")
                break
            if stage=="successor" and usable(record) is None:break
    print("Initial attempts",attempts())


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["freeze"]:freeze();print("Immutable manifest prepared; offline")
    elif sys.argv[1:]==["generate"]:generate()
    else:raise SystemExit("Use: freeze | generate")
