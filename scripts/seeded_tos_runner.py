"""Separate, bounded seeded ToS generation and local evaluation.

CLI: prepare | generate | evaluate | show. Only generate can call Azure.
"""

import ast
import csv
import hashlib
import json
import math
import re
import statistics
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/crossword_tos_paper"))
import runner as cw  # Existing paper-prompt transcription, safety checks and DFS worker.
import semantic_audit as cw_semantic
from scripts.game24_precision_extension import reconstruct, validate
from scripts.game24_tot_upstream import runner as azure
from scripts.verify_game24_tos import SUCCESSOR_PROMPT, GOAL_PROMPT

SEEDS = (11, 22, 33)
TASKS = ("game24", "crosswords")
OUT = {task: ROOT / "results" / task / "tos_seeded_v1" for task in TASKS}
VERSION = "seeded-tos-v1"
GAME24_LIMIT_SECONDS = 10
CROSSWORD_LIMIT_SECONDS = 300


def now():
    return datetime.now(timezone.utc).isoformat()


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha_json(value):
    return sha_bytes(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())


def sha_file(path):
    return sha_bytes(Path(path).read_bytes())


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")


def write_existing(path, value):
    temporary = Path(str(path) + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def csv_rows(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def notebook_cells():
    n = read(ROOT / "notebooks/01_awwab_game24_crosswords.ipynb")
    return {c.get("id"): "".join(c["source"]) for c in n["cells"]}


def prompts(task):
    if task == "game24":
        saved = read(ROOT / "results/game24/fresh_tos/attempt_01/01_successor_request.json")
        goal = read(ROOT / "results/game24/fresh_tos/attempt_01/02_goal_request.json")
        assert saved["messages"] == [{"role": "user", "content": SUCCESSOR_PROMPT}]
        assert goal["messages"][-1] == {"role": "user", "content": GOAL_PROMPT}
        assert saved["max_completion_tokens"] == goal["max_completion_tokens"] == 4096
        return SUCCESSOR_PROMPT, GOAL_PROMPT
    saved = read(ROOT / "results/crosswords/tos_paper_reproduction_v1/attempt_01/01_successor_request.json")
    goal = read(ROOT / "results/crosswords/tos_paper_reproduction_v1/attempt_01/02_goal_request.json")
    a, b = cw.prompt(1, "successor"), cw.prompt(1, "goal")
    assert saved["payload"]["messages"] == [{"role": "user", "content": a}]
    assert goal["payload"]["messages"][-1] == {"role": "user", "content": b}
    assert set(saved["payload"]) == {"model", "messages"} and saved["sdk_timeout_seconds"] == 120
    assert sha_bytes(a.encode()) == cw.PROMPTS["runs"][0]["successor_sha256"]
    assert sha_bytes(b.encode()) == cw.PROMPTS["runs"][0]["goal_sha256"]
    return a, b


def dataset(task):
    if task == "game24":
        path = ROOT / "data/game24/24.csv"
        rows = csv_rows(path)
        pairs = [(int(r["Rank"]), [int(x) for x in r["Puzzles"].split()]) for r in rows]
        assert len(pairs) == 1362 and [i for i, _ in pairs] == list(range(1, 1363))
        return pairs, {"data/game24/24.csv": sha_file(path)}
    inputs, _, hashes = cw.load_inputs()
    assert [x["id"] for x in inputs] == list(range(20))
    return [(x["id"], x) for x in inputs], hashes


def manifest(task, values):
    successor, goal = prompts(task)
    pairs, hashes = dataset(task)
    cells = notebook_cells()
    source = ({"appendix_a_bfs_cell": sha_bytes(cells["325478de"].encode()),
               "exact_validator_cell": sha_bytes(cells["44d571b5"].encode()),
               "original_generation_cell": sha_bytes(cells["85cd7639"].encode())}
              if task == "game24" else
              {"key_aligned_dfs": sha_file(cw.SEARCH_SOURCE),
               "published_dfs": sha_file(cw.PUBLISHED_SOURCE),
               "paper_prompt_transcription": sha_file(cw.HERE / "published_prompts.json"),
               "crossword_source_checks": sha_file(cw.HERE / "runner.py"),
               "crossword_semantic_fixtures": sha_file(cw.HERE / "semantic_audit.py"),
               "independent_evaluator_ast": cw.load_existing_evaluation_context()[3]})
    return {
        "experiment": VERSION, "task": task, "requested_seeds": list(SEEDS),
        "research_question": "How much do independently generated ToS implementations vary in correctness and search cost when the published prompts and evaluation procedure are held fixed and the generation seed changes?",
        "published_prompt_source": "https://arxiv.org/html/2404.11833v3",
        "published_prompt_run": "Appendix B.1 Run 1" if task == "game24" else "Appendix B.2 Run 1",
        "successor_prompt": successor, "successor_prompt_sha256": sha_bytes(successor.encode()),
        "goal_prompt": goal, "goal_prompt_sha256": sha_bytes(goal.encode()),
        "historical_source_sha256": source, "dataset_sha256": hashes,
        "ordered_ids": [i for i, _ in pairs],
        "azure_deployment": values["AZURE_OPENAI_DEPLOYMENT"],
        "azure_api_version": values["AZURE_OPENAI_API_VERSION"],
        "azure_endpoint_sha256": sha_bytes(values["AZURE_OPENAI_ENDPOINT"].encode()),
        "payload_settings": {"seed": "one of 11,22,33; identical on both turns per pair",
                             "n": 1,
                             "max_completion_tokens": 4096 if task == "game24" else "omitted",
                             "temperature": "omitted", "top_p": "omitted", "reasoning_effort": "omitted",
                             "all_other_sampling_parameters": "omitted; provider defaults unknown"},
        "sdk_max_retries": 0, "sdk_timeout_seconds": 120,
        "global_initial_request_budget": 12,
        "generation_policy": "fresh conversation per seed; actual same-seed successor response in goal history; one attempt per stage; errors/ambiguous records never automatically resent; no feedback; auth/unsupported parameter stop paid generation",
        "search_policy": ("Unchanged Appendix A BFS and generated arithmetic/goal; first goal stops; numeric semantics not repaired"
                          if task == "game24" else
                          "Documented key-aligned Appendix A DFS, candidate lists with duplicates/wrong lengths, original ordering and duplicate policy; first goal stops"),
        "validation_policy": ("Independent exact expression check for operators, number multiplicity and exact 24 after search"
                              if task == "game24" else
                              "Independent board evaluation after search; references excluded from model prompt and worker input"),
        "external_puzzle_limit_seconds": GAME24_LIMIT_SECONDS if task == "game24" else CROSSWORD_LIMIT_SECONDS,
        "timing_policy": "search subprocess boundary separated from reconstruction and independent validation; one pass per seed on the same machine; ordinary timing noise remains",
        "failed_generation_policy": "not executable/not evaluated; all planned puzzle IDs retained",
        "seed_caveat": "Provider accepted seed=11 compatibility request; deterministic replay and internal seed enforcement are not guaranteed; no system_fingerprint was returned by that probe.",
    }


def prepare():
    values = azure.azure_config()
    for task in TASKS:
        expected = manifest(task, values)
        path = OUT[task] / "manifest.json"
        if path.exists():
            if read(path) != expected:
                raise RuntimeError(f"{task}: manifest drift; preserve this directory and use a new named version")
        else:
            if OUT[task].exists():
                raise RuntimeError(f"{task}: directory exists without manifest; inspect before proceeding")
            save_new(path, expected)
    return values


def folder(task, seed):
    if task not in TASKS or seed not in SEEDS:
        raise ValueError((task, seed))
    return OUT[task] / f"seed_{seed:02d}"


def request(task, seed, stage, values):
    succ, goal = prompts(task)
    messages = [{"role": "user", "content": succ}]
    if stage == "goal":
        predecessor = response_record(task, seed, "successor", values)
        content = usable_content(predecessor)
        if content is None:
            raise RuntimeError("Successor lacks a usable completion; goal request is skipped")
        messages += [{"role": "assistant", "content": content}, {"role": "user", "content": goal}]
    payload = {"model": values["AZURE_OPENAI_DEPLOYMENT"], "messages": messages,
               "seed": seed, "n": 1}
    if task == "game24":
        payload["max_completion_tokens"] = 4096
    return {"experiment": VERSION, "task": task, "seed": seed, "stage": stage,
            "manifest_sha256": sha_json(read(OUT[task] / "manifest.json")),
            "azure_api_version": values["AZURE_OPENAI_API_VERSION"],
            "azure_endpoint_sha256": sha_bytes(values["AZURE_OPENAI_ENDPOINT"].encode()),
            "payload": payload, "sdk_max_retries": 0, "sdk_timeout_seconds": 120,
            "omitted_parameters": ["temperature", "top_p", "reasoning_effort", "max_tokens"] +
                                  ([] if task == "game24" else ["max_completion_tokens"])}


def paths(task, seed, stage):
    prefix = "01_successor" if stage == "successor" else "02_goal"
    base = folder(task, seed)
    return tuple(base / f"{prefix}_{suffix}" for suffix in ("request.json", "response.json", "error.json", "raw_response.txt", "source.py"))


def saved_call(task, seed, stage, expected):
    req, resp, err, raw, source = paths(task, seed, stage)
    if not req.exists():
        if any(p.exists() for p in (resp, err, raw, source)):
            raise RuntimeError("Response/error exists without request; no resend")
        return None
    if read(req) != expected:
        raise RuntimeError("Saved request differs in seed, conversation or settings; no reuse")
    if resp.exists() and err.exists():
        raise RuntimeError("Both response and error exist; inspect")
    if resp.exists():
        record = read(resp)
        if record["request_sha256"] != sha_json(expected) or not raw.exists():
            raise RuntimeError("Saved response provenance incomplete")
        if record["raw_sha256"] != sha_file(raw) or record["body"] != json.loads(raw.read_text(encoding="utf-8")):
            # Raw check unchanged; the extra labels only explain the failure.
            from scripts.hash_compare import compare_file, describe
            raise RuntimeError(f"Saved raw response differs ({raw.name}: {describe(compare_file(raw, record['raw_sha256']))})")
        return "response", record
    if err.exists():
        record = read(err)
        if record["request_sha256"] != sha_json(expected):
            raise RuntimeError("Saved error provenance differs")
        return "error", record
    raise RuntimeError("Saved request without outcome is ambiguous; no automatic resend")


def response_record(task, seed, stage, values):
    expected = request(task, seed, "successor", values) if stage == "successor" else request(task, seed, "goal", values)
    saved = saved_call(task, seed, stage, expected)
    if not saved or saved[0] != "response":
        raise RuntimeError(f"{task} seed {seed} {stage}: no saved response")
    return saved[1]


def usable_content(record):
    body = record["body"]
    choices = body.get("choices") or []
    if len(choices) != 1 or choices[0].get("index") != 0 or choices[0].get("finish_reason") != "stop":
        return None
    content = (choices[0].get("message") or {}).get("content")
    if not isinstance(content, str) or not content.strip():
        return None
    try:
        cw.extract_python(content)
    except (SyntaxError, ValueError):
        return None
    return content


def error_details(exc, key):
    body = getattr(exc, "body", None)
    provider = body.get("error", body) if isinstance(body, dict) else {}
    if not isinstance(provider, dict):
        provider = {}
    def clean(x):
        return str(x).replace(key, "[REDACTED]") if x is not None else None
    return {"exception_type": type(exc).__name__, "http_status": getattr(exc, "status_code", None),
            "provider_code": clean(provider.get("code")), "provider_type": clean(provider.get("type")),
            "provider_param": clean(provider.get("param")), "provider_message": clean(provider.get("message") or str(exc))}


def stop_paid(error):
    details = error["details"]
    status = details.get("http_status")
    code = (details.get("provider_code") or "").lower()
    message = (details.get("provider_message") or "").lower()
    if status in (401, 403) or details["exception_type"] in ("AuthenticationError", "PermissionDeniedError"):
        return True
    return ("unsupported" in code or "unsupported" in message or "not supported" in message or
            "unrecognized parameter" in message or "unknown parameter" in message)


def attempted_total():
    return sum(1 for task in TASKS for seed in SEEDS for stage in ("successor", "goal")
               if paths(task, seed, stage)[0].exists())


def perform_call(task, seed, stage, values, client):
    expected = request(task, seed, stage, values)
    saved = saved_call(task, seed, stage, expected)
    if saved:
        return saved
    if attempted_total() >= 12:
        raise RuntimeError("Twelve-request initial generation budget exhausted")
    req, resp, err, raw, source = paths(task, seed, stage)
    save_new(req, expected)  # Before network access; an interruption is ambiguous.
    started = perf_counter()
    try:
        response = client.with_options(max_retries=0, timeout=120).chat.completions.with_raw_response.create(**expected["payload"])
        body_text = response.text if isinstance(response.text, str) else response.text()
        body_text = body_text.replace(values["AZURE_OPENAI_API_KEY"], "[REDACTED]")
        raw.write_text(body_text, encoding="utf-8")
        body = json.loads(body_text)
        record = {"request_sha256": sha_json(expected), "raw_sha256": sha_file(raw),
                  "duration_seconds": perf_counter() - started, "returned_model": body.get("model"),
                  "system_fingerprint": body.get("system_fingerprint"), "usage": body.get("usage"),
                  "finish_reasons": [c.get("finish_reason") for c in body.get("choices", [])],
                  "body": body, "saved_utc": now()}
        save_new(resp, record)
        content = usable_content(record)
        if content is not None:
            try:
                source.write_text(cw.extract_python(content), encoding="utf-8")
            except (SyntaxError, ValueError):
                pass
        return "response", record
    except Exception as exc:
        if not raw.exists() and not resp.exists():
            record = {"request_sha256": sha_json(expected), "duration_seconds": perf_counter() - started,
                      "details": error_details(exc, values["AZURE_OPENAI_API_KEY"]),
                      "usage": None, "saved_utc": now()}
            save_new(err, record)
            return "error", record
        raise  # Saved raw response but failed local processing; no resend.


def generate(task_filter=None):
    values = prepare()
    client = azure.azure_client(values)
    for task in ((task_filter,) if task_filter else TASKS):
        for seed in SEEDS:
            print(f"{task} seed {seed}", flush=True)
            for stage in ("successor", "goal"):
                try:
                    kind, record = perform_call(task, seed, stage, values, client)
                except RuntimeError as exc:
                    print(f"STOP: {task} seed {seed} {stage}: {exc}", flush=True)
                    raise
                print(stage, kind, "finish", record.get("finish_reasons"), "usage", (record.get("usage") or {}).get("total_tokens"), flush=True)
                if kind == "error":
                    if stop_paid(record):
                        raise RuntimeError("Authentication or unsupported-parameter error; further paid calls stopped")
                    break
                if stage == "successor" and usable_content(record) is None:
                    print("Unusable successor; goal skipped for this seed", flush=True)
                    break
    print("Initial generation attempts:", attempted_total())


def safe_tree(source):
    original = cw.SAFE_IMPORTS
    cw.SAFE_IMPORTS = original | {"fractions"}
    try:
        return cw._safe_source_tree(source)
    finally:
        cw.SAFE_IMPORTS = original


def game24_entrypoint(tree, component):
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    matches = ([n for n in functions if "successor" in n.name.lower()] if component == "successor"
               else [n for n in functions if "goal" in n.name.lower()])
    if len(matches) != 1:
        raise ValueError(f"Ambiguous {component} entrypoint: {[x.name for x in matches]}")
    node = matches[0]
    if (node.args.vararg or node.args.kwarg or node.args.kwonlyargs or
            len(node.args.posonlyargs + node.args.args) != 1):
        raise ValueError(f"Unsupported {component} signature for {node.name}")
    return node.name, ["state"]


def source_check(task, seed):
    values = azure.azure_config()
    result = {"task": task, "seed": seed, "status": "NOT_EXECUTABLE", "selections": [], "reason": ""}
    for stage in ("successor", "goal"):
        try:
            record = response_record(task, seed, stage, values)
            content = usable_content(record)
            if content is None:
                raise ValueError("Incomplete, empty, truncated or unparseable completion")
            path = paths(task, seed, stage)[4]
            source = cw.extract_python(content)
            if not path.exists():
                path.write_text(source, encoding="utf-8")
            if path.read_text(encoding="utf-8") != source:
                raise RuntimeError("Source differs from raw response extraction")
            tree = safe_tree(source) if task == "game24" else cw._safe_source_tree(source)
            name, roles = (game24_entrypoint(tree, stage) if task == "game24" else cw._detect_entrypoint(tree, stage))
            result["selections"].append({"stage": stage, "source_file": path.name,
                                         "source_sha256": sha_bytes(source.encode()), "entrypoint": name,
                                         "parameter_roles": roles})
        except Exception as exc:
            result["reason"] = f"{stage}: {type(exc).__name__}: {exc}"
            break
    else:
        result["status"] = "PASS"
    path = folder(task, seed) / "source_check_v2.json"
    if path.exists():
        if read(path) != result:
            raise RuntimeError("Saved source check differs; inspect")
    else:
        save_new(path, result)
    return result


def game24_worker(work):
    import builtins
    cells = notebook_cells()
    ns = {}
    exec(compile(cells["325478de"], "<appendix-a-bfs>", "exec"), ns)
    funcs = []
    for item in work["selections"]:
        path = Path(work["folder"]) / item["source_file"]
        source = path.read_text(encoding="utf-8")
        if sha_bytes(source.encode()) != item["source_sha256"]:
            raise RuntimeError("Generated source hash drift")
        tree = safe_tree(source)
        if game24_entrypoint(tree, item["stage"]) != (item["entrypoint"], item["parameter_roles"]):
            raise RuntimeError("Generated entrypoint drift")
        allowed = {name: getattr(builtins, name) for name in cw.SAFE_BUILTIN_NAMES}
        def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
            if level or name.split(".")[0] not in (cw.SAFE_IMPORTS | {"fractions"}):
                raise ImportError(f"Generated import blocked: {name}")
            return builtins.__import__(name, globals, locals, fromlist, level)
        allowed["__import__"] = safe_import
        local = {"__builtins__": allowed}
        exec(compile(source, str(path), "exec"), local)
        funcs.append(local[item["entrypoint"]])
    successor, goal = funcs
    if work["mode"] == "semantic":
        findings = {}
        for state in ([1, 1, 4, 6], [0, 1], [3, 3, 8, 8]):
            original = state.copy()
            output = successor(state)
            findings[str(state)] = {"input_unchanged": state == original,
                                    "list_returned": isinstance(output, list),
                                    "successor_lengths_valid": isinstance(output, list) and all(isinstance(x, list) and len(x) == len(state)-1 for x in output)}
        findings["goal_24"] = bool(goal([24]))
        findings["goal_23"] = bool(goal([23]))
        findings["goal_24_with_extra"] = bool(goal([24, 1]))
        return {"semantic": findings}
    numbers = work["numbers"]
    started = perf_counter()
    path, expanded, generated = ns["bfs"](numbers.copy(), successor, goal)
    search_seconds = perf_counter() - started
    started = perf_counter()
    expression = reconstruct(path, numbers, bool(path and any(isinstance(x, Fraction) for state in path for x in state)))
    reconstruction_seconds = perf_counter() - started
    started = perf_counter()
    valid, exact = validate(expression, numbers) if expression else (False, None)
    validation_seconds = perf_counter() - started
    status = ("SEARCH_EXHAUSTED" if path is None else "RECONSTRUCTION_FAILURE" if not expression else
              "VALID_SOLUTION" if valid else "INVALID_OUTPUT")
    return {"status": status, "goal_found": path is not None, "expression": expression,
            "independently_valid": valid, "exact_expression_value": str(exact) if exact is not None else None,
            "accepted_state_value": str(path[-1][0]) if path else None,
            "expanded_states": expanded, "generated_states": generated,
            "search_seconds": search_seconds, "reconstruction_seconds": reconstruction_seconds,
            "validation_seconds": validation_seconds}


def run_subprocess(args, work, limit):
    with tempfile.TemporaryDirectory(prefix="seeded_tos_") as directory:
        started = perf_counter()
        try:
            proc = subprocess.run([sys.executable, *args], input=json.dumps(work), text=True,
                                  capture_output=True, cwd=directory, timeout=limit, check=False)
            elapsed = perf_counter() - started
            if proc.returncode:
                return {"status": "ERROR", "error": proc.stderr[-2000:] or f"worker exit {proc.returncode}",
                        "search_seconds": elapsed}
            result = json.loads(proc.stdout)
            result["worker_elapsed_seconds"] = elapsed
            return result
        except subprocess.TimeoutExpired:
            return {"status": "RESOURCE_LIMITED", "error": "external process time limit", "search_seconds": perf_counter()-started}
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return {"status": "ERROR", "error": f"{type(exc).__name__}: {exc}", "search_seconds": perf_counter()-started}


def semantic_check(task, seed, check):
    path = folder(task, seed) / "semantic_check_v2.json"
    if path.exists():
        return read(path)
    if check["status"] != "PASS":
        result = {"status": "NOT_RUN", "reason": "source safety/interface check failed"}
    else:
        try:
            if task == "crosswords":
                a, b = check["selections"]
                findings = cw_semantic.audit(folder(task, seed)/a["source_file"],
                                             {"source_sha256":a["source_sha256"], "entrypoint":a["entrypoint"],"parameter_roles":a["parameter_roles"]},
                                             folder(task, seed)/b["source_file"],
                                             {"source_sha256":b["source_sha256"], "entrypoint":b["entrypoint"],"parameter_roles":b["parameter_roles"]},
                                             timeout_seconds=10)
                fail_keys = ("cross_clue_row_example", "cross_clue_column_example", "changes_filled_letter",
                             "mutates_board_or_candidates", "accepts_invalid_goal", "rejects_valid_goal", "rejects_valid_one_cell_completion")
                defects = [key for key in fail_keys if findings[key]]
            else:
                work = {"mode":"semantic", "folder":str(folder(task,seed)), "selections":check["selections"]}
                output = run_subprocess([str(Path(__file__).resolve()), "_game24_worker"], work, 10)
                if "semantic" not in output:
                    raise RuntimeError(output.get("error", output["status"]))
                findings = output["semantic"]
                defects = [key for key,v in findings.items() if isinstance(v,dict) and not all(v.values())]
                defects += [key for key,expected in (("goal_24",True),("goal_23",False),("goal_24_with_extra",False)) if findings[key] != expected]
            result = {"status": "PASS" if not defects else "FAILED", "defects": defects, "findings": findings,
                      "note": "Controlled fixtures only; safe executable pairs remain eligible even when a semantic fixture fails"}
        except Exception as exc:
            result = {"status": "FAILED", "reason": f"{type(exc).__name__}: {exc}", "findings": None}
    save_new(path, result)
    return result


def puzzle(task, seed, pid, value, check, evaluator=None, problems=None, references=None):
    # Earlier ID-0 pilot records are preserved: v1 lacked search timing and
    # v2 combined reconstruction with validation. v3 separates all boundaries.
    puzzle_directory = "puzzles_v3" if task == "crosswords" else "puzzles"
    path = folder(task, seed) / puzzle_directory / f"puzzle_{pid:04d}.json"
    manifest_hash = sha_json(read(OUT[task]/"manifest.json"))
    if path.exists():
        prior = read(path)
        if prior["manifest_sha256"] != manifest_hash or prior["source_check_sha256"] != sha_json(check):
            raise RuntimeError("Saved puzzle configuration differs")
        return prior
    work = {"folder": str(folder(task,seed)), "selections": check["selections"]}
    if task == "game24":
        work.update(mode="evaluate",numbers=value)
        output = run_subprocess([str(Path(__file__).resolve()), "_game24_worker"], work, GAME24_LIMIT_SECONDS)
        output.pop("worker_elapsed_seconds", None)  # BFS time is measured inside the worker.
    else:
        work["input"] = value
        output = run_subprocess([str(cw.HERE/"runner.py"), "_worker"],
                                {"input":value,"folder":work["folder"],"selections":[
                                    {"prefix":"01_successor" if x["stage"]=="successor" else "02_goal", "source_file":x["source_file"],"source_sha256":x["source_sha256"],"entrypoint":x["entrypoint"],"parameter_roles":x["parameter_roles"]}
                                    for x in check["selections"]]}, CROSSWORD_LIMIT_SECONDS)
        search_goal_found = output.get("status") == "GOAL_FOUND"
        output["reconstruction_seconds"] = 0.0
        output["validation_seconds"] = 0.0
        if search_goal_found:
            try:
                started = perf_counter()
                board = cw.board_for_evaluator(output["path"][-1])
                output["reconstruction_seconds"] = perf_counter()-started
                output["board"] = list(board)
                started = perf_counter()
                output["evaluation"] = evaluator(board, problems[pid], references[pid])
                output["validation_seconds"] = perf_counter()-started
            except Exception as exc:
                output["status"] = "ERROR"
                output["error"] = f"Independent evaluation: {type(exc).__name__}: {exc}"
        output["search_seconds"] = output.pop("worker_elapsed_seconds", output.get("search_seconds"))
        output["goal_found"] = search_goal_found
        output["independently_valid"] = (output.get("evaluation") or {}).get("puzzle_correct") is True
        output["generated_states"] = output.get("generated_successors")
        output.pop("path", None)  # Final board and counters retained; no reference enters worker.
    output.update(task=task, seed=seed, puzzle_id=pid, manifest_sha256=manifest_hash,
                  source_check_sha256=sha_json(check), saved_utc=now())
    save_new(path, output)
    return output


def evaluate(task_filter=None):
    prepare()
    for task in ((task_filter,) if task_filter else TASKS):
        pairs,_ = dataset(task)
        evaluator, problems, references, _ = (cw.load_existing_evaluation_context() if task=="crosswords" else (None,None,None,None))
        for seed in SEEDS:
            check=source_check(task,seed)
            sem=semantic_check(task,seed,check)
            print(task,seed,"source",check["status"],"semantic",sem["status"],sem.get("defects",sem.get("reason","")),flush=True)
            if check["status"] != "PASS":
                continue
            for pid,value in pairs:
                outcome=puzzle(task,seed,pid,value,check,evaluator,problems,references)
                if pid==pairs[0][0] or pid%100==0:
                    print(task,seed,pid,outcome["status"],flush=True)
    summarize(task_filter)


def summarize(task_filter=None):
    summaries={}
    for task in ((task_filter,) if task_filter else TASKS):
        pairs,_=dataset(task)
        rows=[]
        for seed in SEEDS:
            base=folder(task,seed)
            check=read(base/"source_check_v2.json") if (base/"source_check_v2.json").exists() else {"status":"NOT_RUN"}
            sem=read(base/"semantic_check_v2.json") if (base/"semantic_check_v2.json").exists() else {"status":"NOT_RUN"}
            outcomes=[]
            for pid,_ in pairs:
                path=base/("puzzles_v3" if task=="crosswords" else "puzzles")/f"puzzle_{pid:04d}.json"
                outcomes.append(read(path) if path.exists() else {"status":"NOT_EVALUATED","puzzle_id":pid})
            calls=[]
            for stage in ("successor","goal"):
                req,resp,err,_,_=paths(task,seed,stage)
                if req.exists():
                    calls.append((read(resp) if resp.exists() else read(err) if err.exists() else None))
            successful=[x for x in calls if x and "body" in x]
            usage=[x.get("usage") for x in successful]
            count=Counter(x["status"] for x in outcomes)
            valid=sum(x.get("independently_valid") is True for x in outcomes)
            complete=check["status"]=="PASS" and count["NOT_EVALUATED"]==0
            rows.append({"seed":seed,"planned_puzzles":len(pairs),"source_check":check["status"],
                         "semantic_check":sem["status"],"semantic_defects":";".join(sem.get("defects",[])),
                         "evaluated_puzzles":len(pairs)-count["NOT_EVALUATED"],
                         "goal_found":sum(x.get("goal_found") is True for x in outcomes),
                         "independently_valid":valid,"accuracy":valid/len(pairs) if complete else None,
                         "exhausted":count["SEARCH_EXHAUSTED"]+count["EXHAUSTED"],
                         "invalid_outputs":count["INVALID_OUTPUT"],"reconstruction_failures":count["RECONSTRUCTION_FAILURE"],
                         "errors":count["ERROR"],"resource_limited":count["RESOURCE_LIMITED"],
                         "not_evaluated":count["NOT_EVALUATED"],
                         "expanded_states":sum(x.get("expanded_states") or 0 for x in outcomes),
                         "generated_states":sum(x.get("generated_states") or 0 for x in outcomes),
                         "search_seconds":sum(x.get("search_seconds") or 0 for x in outcomes),
                         "reconstruction_seconds":sum(x.get("reconstruction_seconds") or 0 for x in outcomes),
                         "validation_seconds":sum(x.get("validation_seconds") or 0 for x in outcomes),
                         "shared_901_1000_valid":sum(x.get("independently_valid") is True and 901<=x["puzzle_id"]<=1000 for x in outcomes) if task=="game24" else None,
                         "candidate_consistent":sum((x.get("evaluation") or {}).get("candidate_consistent") is True for x in outcomes) if task=="crosswords" else None,
                         "letter_accuracy_over_20":sum((x.get("evaluation") or {}).get("letter_accuracy") or 0 for x in outcomes)/20 if complete and task=="crosswords" else None,
                         "word_accuracy_over_20":sum((x.get("evaluation") or {}).get("word_accuracy") or 0 for x in outcomes)/20 if complete and task=="crosswords" else None,
                         "generation_attempts":len(calls),"generation_successes":len(successful),
                         "generation_input_tokens":sum((u or {}).get("prompt_tokens",0) for u in usage),
                         "generation_output_tokens":sum((u or {}).get("completion_tokens",0) for u in usage),
                         "generation_total_tokens":sum((u or {}).get("total_tokens",0) for u in usage),
                         "generation_missing_usage":len(calls)-len(successful)+sum(u is None for u in usage),
                         "generation_request_seconds":sum(x.get("duration_seconds",0) for x in calls if x)})
        OUT[task].mkdir(parents=True,exist_ok=True)
        write_csv(OUT[task]/"summary.csv",rows)
        full=[x for x in rows if x["accuracy"] is not None]
        agg={"task":task,"requested_seeds":list(SEEDS),"executable_complete_n":len(full),
             "accuracy_mean":statistics.mean(x["accuracy"] for x in full) if full else None,
             "accuracy_sample_sd":statistics.stdev(x["accuracy"] for x in full) if len(full)>1 else None,
             "new_generation_attempts":sum(x["generation_attempts"] for x in rows),
             "new_generation_total_recorded_tokens":sum(x["generation_total_tokens"] for x in rows),
             "new_generation_request_seconds":sum(x["generation_request_seconds"] for x in rows),
             "local_search_api_calls":0}
        write_existing(OUT[task]/"aggregate.json",agg)
        summaries[task]=(rows,agg)
    return summaries


def show(task_filter=None):
    summaries=summarize(task_filter)
    for task,(rows,agg) in summaries.items():
        if task_filter and task != task_filter:
            continue
        print(task,"aggregate",agg)
        for row in rows:
            print(" seed",row["seed"],"source",row["source_check"],"semantic",row["semantic_check"],
                  "valid",row["independently_valid"],"/",row["planned_puzzles"],
                  "generation",row["generation_attempts"],"calls",row["generation_total_tokens"],"tokens")


if __name__ == "__main__":
    if sys.argv[1:] == ["_game24_worker"]:
        print(json.dumps(game24_worker(json.loads(sys.stdin.read())),ensure_ascii=False))
    elif sys.argv[1:] == ["prepare"]:
        prepare();print("Both immutable manifests prepared; no API calls")
    elif len(sys.argv) in (2, 3) and sys.argv[1] in ("generate", "evaluate", "show") and (len(sys.argv) == 2 or sys.argv[2] in TASKS):
        {"generate": generate, "evaluate": evaluate, "show": show}[sys.argv[1]](sys.argv[2] if len(sys.argv) == 3 else None)
    else:
        raise SystemExit("Use: prepare | generate [game24|crosswords] | evaluate [game24|crosswords] | show [game24|crosswords]")
