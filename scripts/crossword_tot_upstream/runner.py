"""Execute the pinned crossword DFS cells unchanged, with isolated Azure records."""

import ast
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import types
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter


ROOT = Path(__file__).resolve().parents[2]
VENDOR = ROOT / "third_party/tree_of_thought_llm_8050e67"
RESULTS = ROOT / "results/crosswords/tot/upstream_dfs_reproduction_v1"
PROVENANCE = VENDOR / "CROSSWORD_PROVENANCE.json"
NOTEBOOK = VENDOR / "scripts/crosswords/search_crosswords-dfs.ipynb"
COMMIT = "8050e67d0e3a0fddc424d7fa5801538722a4c4cc"
EXPERIMENT = "crossword-tot-upstream-dfs-reproduction-v1"
SEARCH_LIMIT = 100  # Executable pinned notebook cell 8, not a time limit.
MAX_PER_STATE = 3
DEPTH_LIMIT = 10  # Executable cell 7: env.steps < 10.
API_REQUEST_LIMIT = None  # The pinned notebook has no API request cap.
SDK_TIMEOUT_SECONDS = 120  # Operational Azure adaptation.
TOKEN_NOTE = "Explicit token cap omitted; provider/model defaults apply. This differs from upstream max_tokens=1000."


class OperationalFailure(RuntimeError):
    pass


class ResponseFailure(OperationalFailure):
    pass


class PromptRejection(OperationalFailure):
    """Explicit provider invalid_prompt rejection of this puzzle's request."""


class SystematicFailure(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_sha(value):
    return sha(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_new(path, value, raw=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    with path.open("x", encoding="utf-8", newline="") as out:
        out.write(value if raw else json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def replace_json(path, value):
    """Atomic cache checkpoint only; immutable request/results use save_new."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", delete=False,
                                     dir=path.parent, prefix="cache_tmp_") as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write("\n")
        temporary = out.name
    os.replace(temporary, path)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def source_check():
    provenance = read_json(PROVENANCE)
    if provenance["commit"] != COMMIT:
        raise RuntimeError("Pinned crossword commit changed")
    for name, expected in provenance["sha256"].items():
        data = (VENDOR / name).read_bytes()
        if sha(data) != expected:
            raise RuntimeError(f"Pinned source hash changed: {name}")
        blob = b"blob " + str(len(data)).encode() + b"\0" + data
        if hashlib.sha1(blob).hexdigest() != provenance["git_blob_sha1"][name]:
            raise RuntimeError(f"Pinned Git blob hash changed: {name}")
    notebook = read_json(NOTEBOOK)
    for index, expected in provenance["notebook_cell_sha256"].items():
        source = "".join(notebook["cells"][int(index)]["source"])
        if sha(source.encode()) != expected:
            raise RuntimeError(f"Pinned notebook cell {index} changed")
    if ("".join(notebook["cells"][7]["source"]).count("def dfs(env, actions, infos, time_limit, prune, max_per_state):") != 1):
        raise RuntimeError("Expected pinned DFS cell missing")
    local = read_json(ROOT / "data/crosswords/mini0505_0_100_5.json")
    upstream = read_json(VENDOR / "src/tot/data/crosswords/mini0505.json")
    if len(local) != 20 or len(upstream) != 156 or any(local[i] != upstream[5*i] for i in range(20)):
        raise RuntimeError("Local IDs 0–19 do not map to upstream indices 0,5,...,95")
    return {"source_hashes": provenance["sha256"],
            "notebook_cell_hashes": provenance["notebook_cell_sha256"],
            "local_ids": list(range(20)), "upstream_indices": list(range(0, 100, 5))}


def config_from_env():
    from dotenv import dotenv_values
    values = dict(dotenv_values(ROOT / ".env"))
    values.update({key: os.environ[key] for key in (
        "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT",
        "AZURE_OPENAI_API_VERSION") if os.environ.get(key)})
    for key in ("AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION"):
        if not values.get(key):
            raise RuntimeError(f"Missing Azure configuration: {key}")
    return values


def public_config(config):
    return {key: config[key] for key in ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION")}


def manifest(config):
    source = source_check()
    return {
        "experiment": EXPERIMENT, "paper": "https://arxiv.org/html/2305.10601v2",
        "upstream_repository": "https://github.com/princeton-nlp/tree-of-thought-llm",
        "commit": COMMIT, "source_sha256": source["source_hashes"],
        "notebook_cell_sha256": source["notebook_cell_hashes"],
        "dataset_mapping": {"local_ids": source["local_ids"], "upstream_indices": source["upstream_indices"]},
        "config": public_config(config),
        "executable_settings": {"proposal_n": 8, "value_n": 1, "time_limit_visited_states": SEARCH_LIMIT,
                                "max_per_state": MAX_PER_STATE, "depth_condition": "env.steps < 10",
                                "prune": True, "cross_puzzle_cache": True,
                                "max_api_requests_per_puzzle": API_REQUEST_LIMIT},
        "upstream_model_defaults": {"model": "gpt-4", "temperature": 0.7,
                                    "max_tokens": 1000, "stop": None},
        "azure_adaptations": {"model": config["AZURE_OPENAI_DEPLOYMENT"],
                              "temperature": "omitted; unsupported by this deployment in saved Game24 v4 evidence",
                              "token_cap": TOKEN_NOTE, "n": "native, unsplit",
                              "stop": "explicit null, matching upstream None",
                              "sdk_retries": 0, "sdk_timeout_seconds": SDK_TIMEOUT_SECONDS,
                              "failure_policy": "isolated operational/response failures end one puzzle; authentication and unsupported parameters stop batch"},
        "reporting": "Pinned DFS logs visited states but returns no board. Paper-described deepest visited state (first tie) is derived separately; oracle maximum r_word is separate.",
        "reference_policy": "Upstream env.step computes reference rewards/done; DFS ignores done/reward for decisions but logs rewards. References never enter prompts, proposal parsing, pruning, or action ranking.",
    }


def ensure_manifest(config):
    expected = manifest(config)
    path = RESULTS / "manifest.json"
    if path.exists():
        if read_json(path) != expected:
            raise RuntimeError("Saved experiment manifest differs; do not mix request configurations")
    else:
        save_new(path, expected)
    return expected


def azure_client(config):
    from openai import AzureOpenAI
    return AzureOpenAI(api_key=config["AZURE_OPENAI_API_KEY"],
                       azure_endpoint=config["AZURE_OPENAI_ENDPOINT"],
                       api_version=config["AZURE_OPENAI_API_VERSION"],
                       max_retries=0, timeout=SDK_TIMEOUT_SECONDS)


def api_kwargs(config, prompt, n, stop):
    payload = {"model": config["AZURE_OPENAI_DEPLOYMENT"],
               "messages": [{"role": "user", "content": prompt}], "n": n, "stop": stop}
    assert "temperature" not in payload and "max_tokens" not in payload and "max_completion_tokens" not in payload
    return payload


def classify_error(exc):
    name = type(exc).__name__.lower()
    message = str(exc).lower()
    status = getattr(exc, "status_code", None)
    if status in (401, 403) or any(s in name for s in ("authentication", "permissiondenied")):
        return "SYSTEMATIC_AUTH"
    if status == 400 or "badrequest" in name or any(s in message for s in
                                                    ("unsupported", "not supported", "unrecognized parameter", "unknown parameter")):
        return "SYSTEMATIC_PARAMETER"
    return "OPERATIONAL"


def _body_text(raw):
    return raw.text if isinstance(raw.text, str) else raw.text()


def _extract_choices(body, n):
    choices = body.get("choices") or []
    if len(choices) != n or [x.get("index") for x in choices] != list(range(n)):
        raise ResponseFailure(f"Expected {n} ordered response choices; received {[x.get('index') for x in choices]}")
    texts = []
    for choice in choices:
        content = (choice.get("message") or {}).get("content")
        if choice.get("finish_reason") != "stop" or not isinstance(content, str) or not content.strip():
            raise ResponseFailure(f"Empty or truncated response choice {choice.get('index')}: {choice.get('finish_reason')}")
        texts.append(content)
    return texts


def compatibility(config, client=None):
    """Only the n=8 proposal shape needs a live probe; n=1/stop=null is saved."""
    ensure_manifest(config)
    prior = read_json(ROOT / "results/game24/tot/upstream_reproduction_v5_omit_temperature_300_requests/compatibility.json")
    if (prior["status"] != "passed" or prior["settings"]["deployment"] != config["AZURE_OPENAI_DEPLOYMENT"]
            or prior["settings"]["api_version"] != config["AZURE_OPENAI_API_VERSION"]
            or not any(p["name"] == "single_sample" and p["status"] == "ok" and p["requested"].get("stop") is None for p in prior["probes"])):
        raise RuntimeError("Saved single-sample compatibility evidence does not match configuration")
    folder = RESULTS / "compatibility"
    payload = api_kwargs(config, "Reply with one short word.", 8, None)
    request = {"experiment": EXPERIMENT, "purpose": "native_n8_stop_null",
               "config": public_config(config), "api_kwargs": payload,
               "prior_n1_evidence": "results/game24/tot/upstream_reproduction_v5_omit_temperature_300_requests/compatibility.json"}
    req, resp, err, rawpath = (folder / name for name in
                               ("request.json", "response.json", "error.json", "raw_response.txt"))
    if req.exists():
        if read_json(req) != request:
            raise RuntimeError("Saved compatibility request differs")
        if resp.exists():
            record = read_json(resp)
            if (record["request_sha256"] != json_sha(request)
                    or record["raw_sha256"] != sha(rawpath.read_bytes())):
                raise RuntimeError("Saved compatibility response integrity mismatch")
            _extract_choices(record["body"], 8)
            return {"status": "saved_pass", "record": record}
        if err.exists():
            return {"status": "saved_error", "record": read_json(err)}
        raise RuntimeError("Ambiguous saved compatibility request; no automatic resend")
    if resp.exists() or err.exists() or rawpath.exists():
        raise RuntimeError("Compatibility response exists without request")
    if client is None:
        client = azure_client(config)
    save_new(req, request)
    start = perf_counter()
    try:
        raw = client.chat.completions.with_raw_response.create(**payload)
        body_text = _body_text(raw)
        save_new(rawpath, body_text, raw=True)
        body = json.loads(body_text)
        record = {"status": "ok", "request_sha256": json_sha(request),
                  "raw_sha256": sha(body_text.encode()), "body": body,
                  "returned_model": body.get("model"), "usage": body.get("usage"),
                  "duration_seconds": perf_counter() - start,
                  "saved_at_utc": utc_now()}
        save_new(resp, record)
        _extract_choices(body, 8)
        return {"status": "new_pass", "record": record}
    except Exception as exc:
        if not rawpath.exists() and not resp.exists():
            save_new(err, {"status": "error", "request_sha256": json_sha(request),
                           "classification": classify_error(exc), "type": type(exc).__name__,
                           "message": str(exc), "duration_seconds": perf_counter() - start,
                           "saved_at_utc": utc_now()})
        raise


def require_compatibility(config):
    ensure_manifest(config)
    folder = RESULTS / "compatibility"
    if not (folder / "response.json").exists():
        raise RuntimeError("Run the n=8 compatibility cell before the pilot")
    result = compatibility(config, client=None)  # Saved path only; never sends a call.
    if result["status"] != "saved_pass":
        raise RuntimeError("n=8 compatibility has not passed")


class CheckpointCache(dict):
    def __init__(self, initial, checkpoint):
        super().__init__(initial)
        self.checkpoint = checkpoint

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        self.checkpoint()


def _cache_snapshot(env):
    return {"proposal_cache": dict(env.cache), "value_cache": dict(env.prompt_status_cache)}


def _previous_cache(puzzle_id):
    if puzzle_id == 0:
        return {"proposal_cache": {}, "value_cache": {}}
    previous = puzzle_folder(puzzle_id - 1)
    if not (previous / "result.json").exists():
        raise RuntimeError(f"Prior puzzle {puzzle_id-1} has no result; run IDs in order")
    return read_json(previous / "cache_after.json")


def _install_sources(gpt_boundary):
    """Execute exact pinned cell-5 and cell-7 source; extract only cell-4 function."""
    source_check()
    notebook = read_json(NOTEBOOK)
    source4, source5, source7 = ("".join(notebook["cells"][i]["source"]) for i in (4, 5, 7))
    fake = types.ModuleType("tot.models")
    fake.gpt = gpt_boundary
    old_model = sys.modules.get("tot.models")
    old_path = list(sys.path)
    sys.path.insert(0, str(VENDOR / "src"))
    sys.modules["tot.models"] = fake
    try:
        spec = importlib.util.spec_from_file_location("pinned_crossword_env", VENDOR / "src/tot/tasks/crosswords.py")
        environment_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(environment_module)
        from tot.tasks import base as imported_base
        from tot.prompts import crosswords as imported_prompts
        if (Path(imported_base.__file__).resolve() != (VENDOR / "src/tot/tasks/base.py").resolve()
                or Path(imported_prompts.__file__).resolve() != (VENDOR / "src/tot/prompts/crosswords.py").resolve()):
            raise RuntimeError("A non-pinned tot task or prompt module is already imported")
        prompt_spec = importlib.util.spec_from_file_location("pinned_crossword_prompts", VENDOR / "src/tot/prompts/crosswords.py")
        prompts = importlib.util.module_from_spec(prompt_spec)
        prompt_spec.loader.exec_module(prompts)
        namespace = {"propose_prompt": prompts.propose_prompt, "value_prompt": prompts.value_prompt}
        tree4 = ast.parse(source4)
        functions = [node for node in tree4.body if isinstance(node, ast.FunctionDef) and node.name == "prompt_wrap"]
        if len(functions) != 1:
            raise RuntimeError("Pinned prompt_wrap extraction ambiguous")
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(NOTEBOOK) + ":cell4", "exec"), namespace)
        exec(compile(source5, str(NOTEBOOK) + ":cell5", "exec"), namespace)
        exec(compile(source7, str(NOTEBOOK) + ":cell7", "exec"), namespace)
        return environment_module.MiniCrosswordsEnv, namespace
    finally:
        sys.path[:] = old_path
        if old_model is None:
            sys.modules.pop("tot.models", None)
        else:
            sys.modules["tot.models"] = old_model


def puzzle_folder(puzzle_id):
    if puzzle_id not in range(20):
        raise ValueError("Local crossword ID must be 0–19")
    return RESULTS / f"puzzle_{puzzle_id:02d}"


class RecordingTransport:
    def __init__(self, config, puzzle_id, client=None):
        self.config = config
        self.puzzle_id = puzzle_id
        self.folder = puzzle_folder(puzzle_id) / "calls"
        self.client = client
        self.cursor = 0

    def __call__(self, prompt, model="gpt-4", temperature=0.7,
                 max_tokens=1000, n=1, stop=None):
        if (model != "gpt-4" or temperature != 0.7 or max_tokens != 1000
                or stop is not None or n not in (1, 8)):
            raise SystematicFailure("Unexpected pinned upstream model request shape")
        index = self.cursor
        self.cursor += 1
        payload = api_kwargs(self.config, prompt, n, stop)
        request = {"experiment": EXPERIMENT, "puzzle_id": self.puzzle_id,
                   "upstream_index": self.puzzle_id * 5, "call_index": index,
                   "upstream_arguments": {"model": model, "temperature": temperature,
                                          "max_tokens": max_tokens, "n": n, "stop": stop},
                   "config": public_config(self.config), "api_kwargs": payload}
        folder = self.folder / f"call_{index:06d}"
        req, resp, err, rawpath = (folder / name for name in
                                   ("request.json", "response.json", "error.json", "raw_response.txt"))
        if req.exists():
            if read_json(req) != request:
                raise SystematicFailure("Saved call differs from current request")
            if resp.exists():
                record = read_json(resp)
                if (record["request_sha256"] != json_sha(request)
                        or record["raw_sha256"] != sha(rawpath.read_bytes())
                        or record["body"] != json.loads(rawpath.read_text(encoding="utf-8"))):
                    raise SystematicFailure("Saved response integrity mismatch")
                return _extract_choices(record["body"], n)
            if err.exists():
                previous = read_json(err)
                if previous["classification"] == "PROMPT_REJECTION":
                    raise PromptRejection("Saved provider prompt rejection: " + previous["message"])
                if previous["classification"].startswith("SYSTEMATIC"):
                    raise SystematicFailure("Saved systematic API error: " + previous["message"])
                raise OperationalFailure("Saved operational API error: " + previous["message"])
            raise OperationalFailure("Ambiguous saved request; no automatic replay")
        if resp.exists() or err.exists() or rawpath.exists():
            raise SystematicFailure("Call result exists without request")
        if self.client is None:
            raise RuntimeError("Live Azure client required for uncached puzzle call")
        save_new(req, request)
        start = perf_counter()
        try:
            raw = self.client.chat.completions.with_raw_response.create(**payload)
            body_text = _body_text(raw)
            save_new(rawpath, body_text, raw=True)
            body = json.loads(body_text)
            record = {"status": "ok", "request_sha256": json_sha(request),
                      "raw_sha256": sha(body_text.encode()), "body": body,
                      "returned_model": body.get("model"), "usage": body.get("usage"),
                      "duration_seconds": perf_counter() - start,
                      "saved_at_utc": utc_now()}
            save_new(resp, record)
            return _extract_choices(body, n)
        except ResponseFailure:
            raise
        except Exception as exc:
            if not rawpath.exists() and not resp.exists():
                category = classify_error(exc)
                save_new(err, {"status": "error", "request_sha256": json_sha(request),
                               "classification": category, "type": type(exc).__name__,
                               "message": str(exc), "duration_seconds": perf_counter() - start,
                               "saved_at_utc": utc_now()})
                if category == "PROMPT_REJECTION":
                    raise PromptRejection(f"{category}: {exc}") from exc
                if category.startswith("SYSTEMATIC"):
                    raise SystematicFailure(f"{category}: {exc}") from exc
                raise OperationalFailure(f"{category}: {exc}") from exc
            raise ResponseFailure(f"Saved raw response cannot be decoded: {type(exc).__name__}: {exc}") from exc


def _board_from_actions(environment_class, upstream_index, actions):
    replay = environment_class()
    replay.reset(upstream_index)
    for action in actions:
        replay.step(action)
    return ["".join(replay.board[i:i+5]) for i in range(0, 25, 5)]


def _independent_evaluation(board, reference):
    if board is None:
        return None
    reference_rows = ["".join(reference[i:i+5]) for i in range(0, 25, 5)]
    flat = "".join(board)
    ref_flat = "".join(reference_rows)
    rows = board
    cols = ["".join(row[c] for row in rows) for c in range(5)]
    refcols = ["".join(row[c] for row in reference_rows) for c in range(5)]
    return {"letter_accuracy": sum(a == b for a, b in zip(flat, ref_flat)) / 25,
            "word_accuracy": (sum(a == b for a, b in zip(rows, reference_rows)) +
                              sum(a == b for a, b in zip(cols, refcols))) / 10,
            "exact_board": flat == ref_flat,
            "complete": "_" not in flat}


def _call_diagnostics(folder, namespace):
    proposals = []
    values = []
    for path in sorted((folder / "calls").glob("call_*/response.json")):
        record = read_json(path)
        request = read_json(path.parent / "request.json")
        choices = record["body"].get("choices") or []
        if request["api_kwargs"]["n"] == 8:
            parsed = [namespace["parse_response"]((x.get("message") or {}).get("content") or "") for x in choices]
            proposals.append({"call": path.parent.name, "parsed_counts": [len(x or []) for x in parsed],
                              "raw_examples": [(x.get("message") or {}).get("content", "")[:350] for x in choices[:2]]})
        else:
            for choice in choices:
                content = (choice.get("message") or {}).get("content") or ""
                values.append({"call": path.parent.name, "label": content.split("\n")[-1].strip(),
                               "raw_example": content[:350]})
    recognized = {"sure", "maybe", "impossible"}
    return {"proposal_calls": len(proposals),
            "proposal_choices": sum(len(p["parsed_counts"]) for p in proposals),
            "parsed_proposal_choices": sum(x > 0 for p in proposals for x in p["parsed_counts"]),
            "parsed_proposals": sum(x for p in proposals for x in p["parsed_counts"]),
            "value_calls": len(values),
            "recognized_value_labels": sum(v["label"] in recognized for v in values),
            "unrecognized_value_labels": sum(v["label"] not in recognized for v in values),
            "proposal_examples": proposals[:2], "value_examples": values[:2]}


def _puzzle_cost(folder):
    requests = list((folder / "calls").glob("call_*/request.json"))
    responses = [read_json(p) for p in (folder / "calls").glob("call_*/response.json")]
    errors = [read_json(p) for p in (folder / "calls").glob("call_*/error.json")]
    usage = [r.get("usage") for r in responses]
    return {"api_attempts": len(requests), "successful_responses": len(responses),
            "error_records": len(errors),
            "ambiguous_attempts": len(requests) - len(responses) - len(errors),
            "generated_completions": sum(len(r["body"].get("choices") or []) for r in responses),
            "input_tokens": sum((u or {}).get("prompt_tokens", 0) for u in usage),
            "output_tokens": sum((u or {}).get("completion_tokens", 0) for u in usage),
            "total_recorded_tokens": sum((u or {}).get("total_tokens", 0) for u in usage),
            "missing_usage": sum(u is None for u in usage) + len(requests) - len(responses),
            "summed_request_seconds": sum(r["duration_seconds"] for r in responses + errors)}


def run_one(puzzle_id, config, client=None):
    """One puzzle. Saved result is never re-executed; interrupted calls are not resent."""
    ensure_manifest(config)
    folder = puzzle_folder(puzzle_id)
    result_path = folder / "result.json"
    if result_path.exists():
        result = read_json(result_path)
        if result["manifest_sha256"] != json_sha(manifest(config)):
            raise RuntimeError("Saved puzzle manifest differs")
        return result
    cache = _previous_cache(puzzle_id)
    # An interrupted puzzle is recorded as ambiguous instead of replayed.
    if (folder / "calls").exists() or (folder / "cache_live.json").exists():
        live_cache = folder / "cache_live.json"
        if live_cache.exists():
            cache = read_json(live_cache)
        result = {"puzzle_id": puzzle_id, "upstream_index": puzzle_id * 5,
                  "status": "OPERATIONAL_FAILURE", "failure": "Interrupted or ambiguous prior puzzle; no request replay",
                  "manifest_sha256": json_sha(manifest(config)), "infos": [],
                  "paper_deepest_board": None, "independent_evaluation": None,
                  "oracle_best_board": None, "oracle_independent_evaluation": None,
                  "diagnostics": {}, "cost": _puzzle_cost(folder), "saved_at_utc": utc_now()}
        save_new(folder / "cache_after.json", cache)
        save_new(result_path, result)
        return result
    if client is None:
        client = azure_client(config)
    transport = RecordingTransport(config, puzzle_id, client)
    environment_class, namespace = _install_sources(transport)
    env = environment_class()
    env.cache = CheckpointCache(cache["proposal_cache"], lambda: replace_json(folder / "cache_live.json", _cache_snapshot(env)))
    env.prompt_status_cache = CheckpointCache(cache["value_cache"], lambda: replace_json(folder / "cache_live.json", _cache_snapshot(env)))
    env.reset(puzzle_id * 5)
    infos, actions = [], []
    stdout = io.StringIO()
    started = perf_counter()
    status, failure = "SEARCH_COMPLETED", None
    systematic_exc = None
    try:
        with contextlib.redirect_stdout(stdout):
            namespace["dfs"](env, actions, infos, SEARCH_LIMIT, prune=True, max_per_state=MAX_PER_STATE)
    except SystematicFailure as exc:
        status, failure, systematic_exc = "SYSTEMATIC_STOP", str(exc), exc
    except ResponseFailure as exc:
        status, failure = "RESPONSE_FAILURE", str(exc)
    except PromptRejection as exc:
        status, failure = "PROMPT_REJECTION", str(exc)
    except OperationalFailure as exc:
        status, failure = "OPERATIONAL_FAILURE", str(exc)
    except Exception as exc:
        status, failure = "SEARCH_ERROR", f"{type(exc).__name__}: {exc}"
    search_seconds = perf_counter() - started
    cache_after = _cache_snapshot(env)
    save_new(folder / "cache_after.json", cache_after)
    save_new(folder / "stdout_trace.txt", stdout.getvalue(), raw=True)
    reference = env.board_gt
    deepest = max(infos, key=lambda item: item["env_step"]) if infos else None
    oracle = max(infos, key=lambda item: item["info"]["r_word"]) if infos else None
    primary_board = _board_from_actions(environment_class, puzzle_id*5, deepest["actions"]) if deepest else None
    oracle_board = _board_from_actions(environment_class, puzzle_id*5, oracle["actions"]) if oracle else None
    diag = _call_diagnostics(folder, namespace)
    if status == "SEARCH_COMPLETED" and not infos:
        status = "SEARCH_EMPTY"
    if puzzle_id == 0:
        if status == "SYSTEMATIC_STOP":
            diag["batch_gate"] = "BLOCK_SYSTEMATIC_API"
        elif (status == "SEARCH_EMPTY" or
                (diag["proposal_calls"] and diag["parsed_proposal_choices"] == 0) or
                (diag["value_calls"] and diag["recognized_value_labels"] == 0)):
            diag["batch_gate"] = "BLOCK_SYSTEMATIC_FORMAT"
        elif status == "RESPONSE_FAILURE":
            diag["batch_gate"] = "BLOCK_ADAPTER_OR_RESPONSE"
        elif status == "PROMPT_REJECTION":
            diag["batch_gate"] = "INCONCLUSIVE_PROMPT_REJECTION"
        elif status == "SEARCH_ERROR":
            diag["batch_gate"] = "BLOCK_SEARCH_OR_ADAPTER"
        elif status == "OPERATIONAL_FAILURE":
            diag["batch_gate"] = "INCONCLUSIVE_ISOLATED_FAILURE"
        else:
            diag["batch_gate"] = "PASS_FUNCTIONING_PIPELINE"
    result = {"puzzle_id": puzzle_id, "upstream_index": puzzle_id*5,
              "status": status, "failure": failure,
              "manifest_sha256": json_sha(manifest(config)), "infos": infos,
              "raw_trace_file": "stdout_trace.txt", "search_seconds": search_seconds,
              "paper_deepest_actions": deepest["actions"] if deepest else None,
              "paper_deepest_board": primary_board,
              "independent_evaluation": _independent_evaluation(primary_board, reference),
              "oracle_best_actions": oracle["actions"] if oracle else None,
              "oracle_best_board": oracle_board,
              "oracle_independent_evaluation": _independent_evaluation(oracle_board, reference),
              "upstream_oracle_r_word": oracle["info"]["r_word"] if oracle else None,
              "diagnostics": diag, "cost": _puzzle_cost(folder), "saved_at_utc": utc_now()}
    save_new(result_path, result)
    if systematic_exc is not None:
        raise systematic_exc
    return result


def pilot(config, client=None):
    require_compatibility(config)
    return run_one(0, config, client)


def batch(config, client=None):
    require_compatibility(config)
    first = puzzle_folder(0) / "result.json"
    if not first.exists():
        raise RuntimeError("Run the ID 0 pilot cell before the batch")
    pilot_result = read_json(first)
    if pilot_result["manifest_sha256"] != json_sha(manifest(config)):
        raise RuntimeError("Saved pilot uses a different experiment manifest")
    if pilot_result["status"] == "SYSTEMATIC_STOP":
        raise SystematicFailure("Saved pilot stopped for authentication or unsupported request")
    gate = pilot_result.get("diagnostics", {}).get("batch_gate")
    if gate in ("BLOCK_SYSTEMATIC_FORMAT", "BLOCK_ADAPTER_OR_RESPONSE",
                "BLOCK_SEARCH_OR_ADAPTER", "BLOCK_SYSTEMATIC_API"):
        raise RuntimeError(f"Pilot diagnostic blocks batch: {gate}; inspect saved raw replies and parsing")
    if gate not in ("PASS_FUNCTIONING_PIPELINE", "INCONCLUSIVE_ISOLATED_FAILURE",
                    "INCONCLUSIVE_PROMPT_REJECTION"):
        raise RuntimeError("Pilot diagnostic is missing; batch not started")
    outcomes = [pilot_result]
    for puzzle_id in range(1, 20):
        try:
            outcome = run_one(puzzle_id, config, client)
            if outcome["status"] == "SYSTEMATIC_STOP":
                raise SystematicFailure(f"Saved puzzle {puzzle_id} stopped for authentication or unsupported request")
            outcomes.append(outcome)
            print(f"Crossword ToT upstream ID {puzzle_id:02d}: {outcome['status']} "
                  f"({outcome['cost']['api_attempts']} API attempts)", flush=True)
        except SystematicFailure:
            raise
    return outcomes


def summary():
    def sum_cost(rows):
        keys = ("api_attempts", "successful_responses", "error_records", "ambiguous_attempts",
                "generated_completions", "input_tokens", "output_tokens", "total_recorded_tokens",
                "missing_usage", "summed_request_seconds")
        return {key: sum((row.get("cost") or {}).get(key, 0) for row in rows) for key in keys}
    rows = []
    for puzzle_id in range(20):
        path = puzzle_folder(puzzle_id) / "result.json"
        rows.append(read_json(path) if path.exists() else {"puzzle_id": puzzle_id, "status": "NOT_RUN", "cost": _puzzle_cost(puzzle_folder(puzzle_id))})
    batch_cost = sum_cost(rows)
    pilot_cost = rows[0]["cost"]
    incremental_batch_cost = sum_cost(rows[1:])
    compatibility_folder = RESULTS / "compatibility"
    compatibility_response = compatibility_folder / "response.json"
    compatibility_error = compatibility_folder / "error.json"
    comp = read_json(compatibility_response) if compatibility_response.exists() else None
    comp_error = read_json(compatibility_error) if compatibility_error.exists() else None
    comp_usage = (comp or {}).get("usage") or {}
    compatibility_cost = {"api_attempts": int((compatibility_folder / "request.json").exists()),
                          "successful_responses": int(comp is not None), "error_records": int(comp_error is not None),
                          "generated_completions": len(comp["body"].get("choices") or []) if comp else 0,
                          "input_tokens": comp_usage.get("prompt_tokens", 0),
                          "output_tokens": comp_usage.get("completion_tokens", 0),
                          "total_recorded_tokens": comp_usage.get("total_tokens", 0),
                          "missing_usage": int((compatibility_folder / "request.json").exists() and not comp_usage),
                          "summed_request_seconds": sum(x["duration_seconds"] for x in (comp, comp_error) if x)}
    any_result = any(row["status"] != "NOT_RUN" for row in rows)
    return {"planned_puzzles": 20, "completed_search": sum(r["status"] == "SEARCH_COMPLETED" for r in rows),
            "completed_nonexact_boards": sum(r["status"] == "SEARCH_COMPLETED" and
                                              (r.get("independent_evaluation") or {}).get("exact_board") is not True for r in rows),
            "completed_partial_boards": sum(r["status"] == "SEARCH_COMPLETED" and
                                             (r.get("independent_evaluation") or {}).get("complete") is False for r in rows),
            "search_empty": sum(r["status"] == "SEARCH_EMPTY" for r in rows),
            "operational_failures": sum(r["status"] in ("OPERATIONAL_FAILURE", "RESPONSE_FAILURE") for r in rows),
            "prompt_rejections": sum(r["status"] == "PROMPT_REJECTION" for r in rows),
            "resource_limited": sum(r["status"] == "RESOURCE_LIMITED" for r in rows),
            "search_errors": sum(r["status"] == "SEARCH_ERROR" for r in rows),
            "systematic_stops": sum(r["status"] == "SYSTEMATIC_STOP" for r in rows),
            "not_run": sum(r["status"] == "NOT_RUN" for r in rows),
            "paper_deepest_exact_boards": sum((r.get("independent_evaluation") or {}).get("exact_board") is True for r in rows) if any_result else None,
            "oracle_best_exact_boards": sum((r.get("oracle_independent_evaluation") or {}).get("exact_board") is True for r in rows) if any_result else None,
            "paper_deepest_mean_letter_accuracy_over_20": sum((r.get("independent_evaluation") or {}).get("letter_accuracy", 0) for r in rows)/20 if any_result else None,
            "paper_deepest_mean_word_accuracy_over_20": sum((r.get("independent_evaluation") or {}).get("word_accuracy", 0) for r in rows)/20 if any_result else None,
            "pilot_cost_included_in_batch": pilot_cost,
            "batch_total_cost_including_pilot_once": batch_cost,
            "batch_incremental_after_pilot": incremental_batch_cost,
            "compatibility_cost_separate": compatibility_cost,
            "summed_search_seconds": sum(r.get("search_seconds", 0) for r in rows),
            "rows": [{"puzzle_id": r["puzzle_id"], "status": r["status"],
                      "paper_deepest_board": r.get("paper_deepest_board"),
                      "evaluation": r.get("independent_evaluation"),
                      "oracle_best_board": r.get("oracle_best_board"),
                      "oracle_evaluation": r.get("oracle_independent_evaluation"),
                      "cost": r.get("cost")} for r in rows]}
