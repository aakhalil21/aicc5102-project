"""Isolated, opt-in crossword ToS paper reproduction runner.

No function here sends a request unless allow_paid=True. The search worker is
a separate process so a wall-time limit can stop it without changing DFS.
"""

import ast
import builtins
import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = ROOT / "results/crosswords/tos_paper_reproduction_v1"
PROMPTS = json.loads((HERE / "published_prompts.json").read_text(encoding="utf-8"))
SEARCH_SOURCE = HERE / "appendix_a_dfs_key_aligned.py"
PUBLISHED_SOURCE = HERE / "appendix_a_dfs_published.py"
PAPER_URL = "https://arxiv.org/html/2404.11833v3"
TIME_LIMIT_SECONDS = 300
SAFE_IMPORTS = frozenset({"copy", "itertools", "collections", "functools", "math", "re", "string", "typing"})
FORBIDDEN_NAMES = frozenset({"open", "exec", "eval", "compile", "__import__", "input",
                             "globals", "locals", "vars", "getattr", "setattr", "delattr",
                             "breakpoint", "exit", "quit", "print", "__builtins__"})
FORBIDDEN_ATTRIBUTES = frozenset({"system", "popen", "spawn", "fork", "remove", "unlink",
                                  "rmdir", "mkdir", "write_text", "write_bytes", "read_text",
                                  "read_bytes", "connect", "request", "urlopen", "run", "Popen"})
SAFE_BUILTIN_NAMES = ("abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "int",
                      "isinstance", "len", "list", "map", "max", "min", "range", "reversed", "round",
                      "chr", "ord", "iter", "next",
                      "set", "sorted", "str", "sum", "tuple", "zip", "Exception", "ValueError",
                      "IndexError", "TypeError", "KeyError", "ZeroDivisionError")


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha_json(value):
    return sha_bytes(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_new(path, content):
    """Never replace an experiment record; interruption remains visible."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    with path.open("x", encoding="utf-8", newline="") as handle:
        handle.write(content)


def save_new_json(path, value):
    save_new(path, json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def attempt_folder(attempt):
    if attempt not in range(1, 6):
        raise ValueError("Published run number must be 1 through 5")
    return RESULTS / f"attempt_{attempt:02d}"


def prompt(attempt, stage):
    record = PROMPTS["runs"][attempt - 1]
    return record["successor_initial_user" if stage == "successor" else "goal_initial_user"]


def response_text(attempt, prefix):
    folder = attempt_folder(attempt)
    request = read_json(folder / f"{prefix}_request.json")
    record = read_json(folder / f"{prefix}_response.json")
    raw = (folder / f"{prefix}_raw_response.txt").read_text(encoding="utf-8")
    if (record["request_sha256"] != sha_json(request)
            or record["raw_sha256"] != sha_bytes(raw.encode())
            or record["body"] != json.loads(raw)):
        raise RuntimeError(f"Saved {prefix} request/response hash mismatch")
    choices = record["body"].get("choices") or []
    if len(choices) != 1 or choices[0].get("index") != 0:
        raise RuntimeError(f"{prefix}: expected one ordered completion choice")
    content = choices[0].get("message", {}).get("content")
    if not isinstance(content, str):
        raise RuntimeError(f"{prefix}: response content is not text")
    return content


def make_request(attempt, stage, config):
    if stage not in ("successor", "goal"):
        raise ValueError(stage)
    messages = [{"role": "user", "content": prompt(attempt, "successor")}]
    if stage == "goal":
        predecessor = read_json(attempt_folder(attempt) / "01_successor_request.json")
        if (predecessor["payload"]["model"] != config["AZURE_OPENAI_DEPLOYMENT"]
                or predecessor["endpoint"] != config["AZURE_OPENAI_ENDPOINT"]
                or predecessor["api_version"] != config["AZURE_OPENAI_API_VERSION"]):
            raise RuntimeError("Goal turn cannot mix a different saved Azure request configuration")
        messages.extend([
            {"role": "assistant", "content": response_text(attempt, "01_successor")},
            {"role": "user", "content": prompt(attempt, "goal")},
        ])
    payload = {"model": config["AZURE_OPENAI_DEPLOYMENT"], "messages": messages}
    # These are the actual kwargs. The paper states no generation parameters.
    assert "temperature" not in payload and "max_tokens" not in payload and "max_completion_tokens" not in payload
    return {
        "experiment": "crossword-tos-paper-reproduction-v1",
        "paper_run": attempt,
        "stage": stage,
        "source": PAPER_URL,
        "prompt_sha256": PROMPTS["runs"][attempt - 1]["successor_sha256" if stage == "successor" else "goal_sha256"],
        "endpoint": config["AZURE_OPENAI_ENDPOINT"],
        "api_version": config["AZURE_OPENAI_API_VERSION"],
        "payload": payload,
        "sdk_max_retries": 0,
        "sdk_timeout_seconds": 120,
        "paper_generation_parameters": "unspecified",
        "omitted_parameters": "temperature, top_p, n, max_tokens, max_completion_tokens, seed; effective provider defaults unknown",
    }


def extract_python(text):
    """Presentation extraction only; no body edits or error repair."""
    blocks = re.findall(r"```(?:python|py)?[ \t]*\r?\n(.*?)```", text, flags=re.I | re.S)
    if len(blocks) > 1:
        parsed = [ast.parse(block) for block in blocks]
        function_blocks = [i for i, tree in enumerate(parsed)
                           if any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in tree.body)]
        if len(function_blocks) != 1:
            raise ValueError("Multiple code fences contain ambiguous function definitions")
        source = blocks[function_blocks[0]]  # Other fences are non-function examples.
    else:
        source = blocks[0] if blocks else text
    source = source.replace("\r\n", "\n").strip("\r\n") + "\n"
    ast.parse(source)
    return source


def _saved_step(attempt, prefix, request):
    folder = attempt_folder(attempt)
    request_path = folder / f"{prefix}_request.json"
    response_path = folder / f"{prefix}_response.json"
    error_path = folder / f"{prefix}_error.json"
    if not request_path.exists():
        if response_path.exists() or error_path.exists():
            raise RuntimeError(f"{prefix}: response/error without request")
        return None
    if read_json(request_path) != request:
        raise RuntimeError(f"{prefix}: saved request differs; use a new experiment directory")
    if response_path.exists() and error_path.exists():
        raise RuntimeError(f"{prefix}: both response and error exist")
    if response_path.exists():
        response_text(attempt, prefix)
        return {"status": "saved_response", "record": read_json(response_path)}
    if error_path.exists():
        return {"status": "saved_error", "record": read_json(error_path)}
    raise RuntimeError(f"{prefix}: request exists without result; ambiguous call, no automatic replay")


def generation_step(attempt, stage, client, config, allow_paid=False):
    """One initial paper conversation turn, never an automatic retry."""
    prefix = "01_successor" if stage == "successor" else "02_goal"
    request = make_request(attempt, stage, config)
    return _perform_request(attempt, prefix, request, client, allow_paid)


def feedback_step(attempt, component, feedback_text, reason, client, config, allow_paid=False):
    """An explicit new conversation turn after an observed defect; never automatic."""
    if component not in ("successor", "goal") or not feedback_text.strip() or not reason.strip():
        raise ValueError("Feedback needs component, exact user text, and observed reason")
    folder = attempt_folder(attempt)
    prior_feedback = sorted(folder.glob("*_feedback_*_request.json"))
    if prior_feedback:
        previous_prefix = prior_feedback[-1].name.removesuffix("_request.json")
        last_request = read_json(prior_feedback[-1])
        if (last_request.get("component") == component
                and last_request.get("observed_reason") == reason
                and last_request["payload"]["messages"][-1]["content"] == feedback_text):
            if (last_request["endpoint"] != config["AZURE_OPENAI_ENDPOINT"]
                    or last_request["api_version"] != config["AZURE_OPENAI_API_VERSION"]
                    or last_request["payload"]["model"] != config["AZURE_OPENAI_DEPLOYMENT"]):
                raise RuntimeError("Saved feedback request configuration differs")
            return _saved_step(attempt, previous_prefix, last_request)
    elif (folder / "02_goal_response.json").exists():
        previous_prefix = "02_goal"
    else:
        previous_prefix = "01_successor"
    previous = read_json(folder / f"{previous_prefix}_request.json")
    if (previous["payload"]["model"] != config["AZURE_OPENAI_DEPLOYMENT"]
            or previous["endpoint"] != config["AZURE_OPENAI_ENDPOINT"]
            or previous["api_version"] != config["AZURE_OPENAI_API_VERSION"]):
        raise RuntimeError("Feedback turn cannot mix a different saved Azure request configuration")
    messages = list(previous["payload"]["messages"])
    messages.append({"role": "assistant", "content": response_text(attempt, previous_prefix)})
    messages.append({"role": "user", "content": feedback_text})
    prefix = f"{3 + len(prior_feedback):02d}_feedback_{len(prior_feedback) + 1:02d}"
    request = {
        "experiment": "crossword-tos-paper-reproduction-v1",
        "paper_run": attempt, "stage": "observed_defect_feedback",
        "component": component, "observed_reason": reason,
        "source": PAPER_URL, "endpoint": config["AZURE_OPENAI_ENDPOINT"],
        "api_version": config["AZURE_OPENAI_API_VERSION"],
        "payload": {"model": config["AZURE_OPENAI_DEPLOYMENT"], "messages": messages},
        "sdk_max_retries": 0, "sdk_timeout_seconds": 120,
        "paper_generation_parameters": "unspecified",
        "omitted_parameters": "temperature, top_p, n, max_tokens, max_completion_tokens, seed; effective provider defaults unknown",
    }
    return _perform_request(attempt, prefix, request, client, allow_paid)


def _perform_request(attempt, prefix, request, client, allow_paid):
    saved = _saved_step(attempt, prefix, request)
    if saved is not None:
        return saved
    if not allow_paid:
        return {"status": "disabled", "request_sha256": sha_json(request)}
    if client is None:
        raise RuntimeError("Azure client is required only when paid generation is enabled")
    folder = attempt_folder(attempt)
    save_new_json(folder / f"{prefix}_request.json", request)
    started = perf_counter()
    try:
        raw = client.with_options(max_retries=0, timeout=120).chat.completions.with_raw_response.create(**request["payload"])
        duration = perf_counter() - started
        body_text = raw.text if isinstance(raw.text, str) else raw.text()
        save_new(folder / f"{prefix}_raw_response.txt", body_text)
        body = json.loads(body_text)
        record = {
            "status": "ok", "request_sha256": sha_json(request),
            "raw_sha256": sha_bytes(body_text.encode()), "duration_seconds": duration,
            "returned_model": body.get("model"), "usage": body.get("usage"),
            "request_id": raw.headers.get("x-request-id"), "body": body,
            "saved_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        save_new_json(folder / f"{prefix}_response.json", record)
        choices = body.get("choices") or []
        if len(choices) == 1 and choices[0].get("index") == 0:
            content = choices[0].get("message", {}).get("content")
            if isinstance(content, str):
                save_new(folder / f"{prefix}_response_text.txt", content)
                if choices[0].get("finish_reason") == "stop":
                    try:
                        source = extract_python(content)
                    except (SyntaxError, ValueError):
                        pass  # The raw text remains for review/feedback.
                    else:
                        save_new(folder / f"{prefix}_source.py", source)
        return {"status": "new_response", "record": record}
    except Exception as exc:
        error_path = folder / f"{prefix}_error.json"
        if not (folder / f"{prefix}_raw_response.txt").exists() and not (folder / f"{prefix}_response.json").exists():
            save_new_json(error_path, {
                "status": "error", "request_sha256": sha_json(request),
                "duration_seconds": perf_counter() - started,
                "type": type(exc).__name__, "message": str(exc),
                "saved_at_utc": datetime.now(timezone.utc).isoformat(),
            })
        raise


def load_inputs():
    """Paper lists: lowercase 2D arrays, preserving every candidate entry."""
    puzzle_path = ROOT / "data/crosswords/mini0505_0_100_5.json"
    candidate_path = ROOT / "data/crosswords/crossworld.csv"
    puzzles = read_json(puzzle_path)
    with candidate_path.open(newline="", encoding="utf-8-sig") as handle:
        candidates = list(csv.reader(handle))[1:]
    assert len(puzzles) == len(candidates) == 20
    inputs = []
    references = {}
    for puzzle_id, (puzzle, row) in enumerate(zip(puzzles, candidates)):
        horizontal, vertical = json.loads(row[0]), json.loads(row[1])
        assert len(horizontal) == len(vertical) == 5
        assert all(len(slot) == 10 for slot in horizontal + vertical)
        assert all(isinstance(word, str) for slot in horizontal + vertical for word in slot)
        inputs.append({"id": puzzle_id, "clues": puzzle[0],
                       "horizontal_answers": [[word.strip().lower() for word in slot] for slot in horizontal],
                       "vertical_answers": [[word.strip().lower() for word in slot] for slot in vertical]})
        references[puzzle_id] = puzzle[1]
    return inputs, references, {
        "puzzles_file_sha256": sha_bytes(puzzle_path.read_bytes()),
        "candidate_file_sha256": sha_bytes(candidate_path.read_bytes()),
        "inputs_sha256": sha_json(inputs),
    }


def load_existing_evaluation_context():
    """Reuse the unchanged notebook evaluator function without executing its cell."""
    notebook = read_json(ROOT / "notebooks/01_awwab_game24_crosswords.ipynb")
    cell = next(c for c in notebook["cells"] if c.get("id") == "cell-23")
    source = "".join(cell["source"])
    node = next(n for n in ast.parse(source).body
                if isinstance(n, ast.FunctionDef) and n.name == "cw_evaluate_board")
    labels = [f"h{i}" for i in range(1, 6)] + [f"v{i}" for i in range(1, 6)]
    namespace = {"re": re, "CW_LABELS": labels}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<existing-cw-evaluator>", "exec"), namespace)
    inputs, references, _ = load_inputs()
    problems = {}
    boards = {}
    for item in inputs:
        puzzle_id = item["id"]
        slots = item["horizontal_answers"] + item["vertical_answers"]
        problems[puzzle_id] = {"id": puzzle_id,
                               "candidates": {label: tuple(word.upper() for word in words)
                                              for label, words in zip(labels, slots)}}
        letters = references[puzzle_id]
        boards[puzzle_id] = tuple("".join(letters[i:i + 5]).upper()
                                  for i in range(0, 25, 5))
    return namespace["cw_evaluate_board"], problems, boards, sha_bytes(ast.unparse(node).encode())


def _safe_source_tree(source):
    """Reject unrelated effects before the generated module is ever executed."""
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
            pass
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            value = node.value
            try:
                ast.literal_eval(value)
            except (ValueError, TypeError, SyntaxError) as exc:
                raise ValueError("Top-level assignment must be literal-only") from exc
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            pass
        else:
            raise ValueError(f"Unexpected top-level {type(node).__name__}; generated code was not executed")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if (alias.name.split(".")[0] not in SAFE_IMPORTS
                        or any(part.startswith("_") for part in alias.name.split("."))
                        or (alias.asname or "").startswith("_")):
                    raise ValueError(f"Unexpected import {alias.name}; generated code was not executed")
        elif isinstance(node, ast.ImportFrom):
            if (node.level or not node.module or node.module.split(".")[0] not in SAFE_IMPORTS
                    or any(a.name == "*" or a.name.startswith("_") or (a.asname or "").startswith("_") for a in node.names)):
                raise ValueError(f"Unexpected import from {node.module}; generated code was not executed")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.decorator_list:
                raise ValueError("Function decorators are not allowed in generated code")
            for default in list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]:
                try:
                    ast.literal_eval(default)
                except (ValueError, TypeError, SyntaxError) as exc:
                    raise ValueError("Nonliteral function default is not allowed") from exc
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            raise ValueError(f"Unexpected operation {node.id}; generated code was not executed")
        elif isinstance(node, ast.Attribute) and (node.attr.startswith("_") or node.attr in FORBIDDEN_ATTRIBUTES):
            raise ValueError(f"Unexpected attribute {node.attr}; generated code was not executed")
        elif isinstance(node, (ast.Global, ast.Nonlocal, ast.ClassDef)):
            raise ValueError(f"Unexpected {type(node).__name__}; generated code was not executed")
    return tree


def _role(name):
    token = name.lower()
    if token in ("state", "grid", "board", "current_state", "current_grid", "current_board"):
        return "state"
    if "horizontal" in token or "across" in token:
        return "horizontal"
    if "vertical" in token or "down" in token:
        return "vertical"
    return None


def _detect_entrypoint(tree, component):
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    if component == "successor":
        matches = [node for node in functions if "successor" in node.name.lower()]
    else:
        primary = [node for node in functions if "goal" in node.name.lower()]
        matches = primary if primary else [node for node in functions if node.name.lower() == "is_valid_solution"]
    if len(matches) != 1:
        names = [node.name for node in functions]
        raise ValueError(f"{component} function detection ambiguous: candidates {[n.name for n in matches]}, available {names}")
    function = matches[0]
    arguments = function.args
    if arguments.vararg or arguments.kwarg:
        raise ValueError(f"{function.name}: variable-argument signature is unsupported")
    parameters = arguments.posonlyargs + arguments.args + arguments.kwonlyargs
    roles = [_role(parameter.arg) for parameter in parameters]
    if len(parameters) != 3 or sorted(roles, key=str) != ["horizontal", "state", "vertical"]:
        raise ValueError(f"{function.name}: expected state, horizontal and vertical candidate parameters; got {[p.arg for p in parameters]}")
    return function.name, roles


def check_attempt(attempt):
    """Save a pass/fail check record for the two initial, unedited model replies."""
    folder = attempt_folder(attempt)
    selections = []
    try:
        for prefix, component in (("01_successor", "successor"), ("02_goal", "goal")):
            record = read_json(folder / f"{prefix}_response.json")
            original = response_text(attempt, prefix)
            if record["body"]["choices"][0].get("finish_reason") != "stop":
                raise ValueError(f"{prefix}: finish reason is not stop")
            path = folder / f"{prefix}_source.py"
            extracted = extract_python(original)
            if not path.exists():
                save_new(path, extracted)  # Recover presentation extraction only; raw reply is unchanged.
            source = path.read_text(encoding="utf-8")
            if source != extracted:
                raise RuntimeError(f"{prefix}: saved source differs from raw response extraction")
            tree = _safe_source_tree(source)
            name, roles = _detect_entrypoint(tree, component)
            selections.append({"prefix": prefix, "source_file": path.name,
                               "source_sha256": sha_bytes(source.encode()),
                               "entrypoint": name, "parameter_roles": roles,
                               "functions": [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]})
        result = {"attempt": attempt, "status": "PASS", "selections": selections,
                  "checks": "raw hash, finish reason, exact extraction, safe AST, unique function and supported signature"}
    except (FileNotFoundError, KeyError, ValueError, SyntaxError, RuntimeError) as exc:
        result = {"attempt": attempt, "status": "FAILED", "reason": f"{type(exc).__name__}: {exc}",
                  "selections": selections}
    path = folder / "auto_check.json"
    if path.exists():
        if read_json(path) != result:
            raise RuntimeError("Saved automatic check differs; preserve records and investigate")
    else:
        save_new_json(path, result)
    return result


def describe_attempt(attempt, check=None):
    """Readable saved evidence; never sends an API request."""
    folder = attempt_folder(attempt)
    print(f"Attempt {attempt}: saved generation")
    for prefix in ("01_successor", "02_goal"):
        record_path = folder / f"{prefix}_response.json"
        error_path = folder / f"{prefix}_error.json"
        if record_path.exists():
            record = read_json(record_path)
            choice = record["body"]["choices"][0] if record["body"].get("choices") else {}
            print(f"{prefix}: model={record.get('returned_model')} finish={choice.get('finish_reason')} usage={record.get('usage')} seconds={record.get('duration_seconds'):.2f}")
            print("Raw generated text:\n" + response_text(attempt, prefix))
        elif error_path.exists():
            error = read_json(error_path)
            print(f"{prefix}: {error.get('type')}: {error.get('message')} (saved error)")
        else:
            print(f"{prefix}: no saved response")
    if check is not None:
        print("Code checks:", check["status"], check.get("reason", ""))
        for item in check.get("selections", []):
            print(item["prefix"], "function=", item["entrypoint"], "signature roles=", item["parameter_roles"],
                  "source SHA256=", item["source_sha256"])


def generate_pair(attempt, client, config, check_after=False):
    """One successor and one goal request at most; saved calls cost zero."""
    for stage in ("successor", "goal"):
        try:
            call = generation_step(attempt, stage, client, config, allow_paid=True)
        except Exception as exc:
            prefix = "01_successor" if stage == "successor" else "02_goal"
            if not (attempt_folder(attempt) / f"{prefix}_error.json").exists():
                raise  # Configuration drift or ambiguous call: stop the batch.
            if type(exc).__name__ in ("AuthenticationError", "PermissionDeniedError", "BadRequestError", "NotFoundError"):
                raise  # Provider configuration cannot be fixed by another attempt.
            check = check_attempt(attempt)
            return {"attempt": attempt, "status": "FAILED", "reason": f"{stage}: {type(exc).__name__}: {exc}", "check": check}
        if call["status"] not in ("new_response", "saved_response"):
            check = check_attempt(attempt)
            return {"attempt": attempt, "status": "FAILED", "reason": f"{stage}: {call['status']}", "check": check}
        record = call["record"]
        choices = record["body"].get("choices") or []
        if (len(choices) != 1 or choices[0].get("index") != 0
                or choices[0].get("finish_reason") != "stop"
                or not isinstance(choices[0].get("message", {}).get("content"), str)):
            check = check_attempt(attempt)
            return {"attempt": attempt, "status": "FAILED", "reason": f"{stage}: incomplete or ambiguous completion", "check": check}
    check = check_attempt(attempt) if check_after else None
    return {"attempt": attempt, "status": "READY" if check is None or check["status"] == "PASS" else "FAILED", "check": check}


def assert_pilot_gate(evaluator, problem, reference):
    """Require saved, independently valid ID 0 before any later generation."""
    folder = attempt_folder(1)
    if not all((folder / f"{prefix}_response.json").exists() for prefix in ("01_successor", "02_goal")):
        raise RuntimeError("Run attempt 1 successor/goal generation before the pilot gate")
    check = check_attempt(1)
    if check["status"] != "PASS":
        raise RuntimeError("Attempt 1 code checks failed; no calls for attempts 2–5")
    pilot = run_puzzle(1, 0, evaluator, problem, reference, allow_evaluation=False)
    evaluation = pilot.get("evaluation") or {}
    if (pilot["status"] != "GOAL_FOUND" or evaluation.get("format_valid") is not True
            or evaluation.get("complete") is not True or evaluation.get("candidate_consistent") is not True):
        raise RuntimeError("Attempt 1 ID 0 pilot lacks an independently valid candidate-consistent board; no calls for attempts 2–5")
    return pilot


def board_for_evaluator(state):
    if not isinstance(state, (list, tuple)) or len(state) != 5:
        raise ValueError("Expected 5x5 state")
    rows = []
    for row in state:
        if not isinstance(row, (list, tuple)) or len(row) != 5:
            raise ValueError("Expected five cells in each row")
        if not all(cell is None or cell == "" or (isinstance(cell, str) and len(cell) == 1) for cell in row):
            raise ValueError("Expected letter or empty cell")
        rows.append("".join("_" if cell is None or cell == "" else cell for cell in row).upper())
    return tuple(rows)


def evaluation_manifest(attempt, inputs_hashes, time_limit_seconds=TIME_LIMIT_SECONDS):
    folder = attempt_folder(attempt)
    check = read_json(folder / "auto_check.json")
    if check["status"] != "PASS":
        raise RuntimeError(f"Attempt {attempt} failed automatic source checks: {check.get('reason')}")
    for item in check["selections"]:
        path = folder / item["source_file"]
        if sha_bytes(path.read_bytes()) != item["source_sha256"]:
            raise RuntimeError("Checked generated source has changed")
        _safe_source_tree(path.read_text(encoding="utf-8"))
    return {"experiment": "crossword-tos-paper-reproduction-v1", "attempt": attempt,
            "ids": list(range(20)), "input_hashes": inputs_hashes,
            "search": "Appendix A DFS with reconstruction key aligned to str(state)",
            "published_dfs_sha256": sha_bytes(PUBLISHED_SOURCE.read_bytes()),
            "search_sha256": sha_bytes(SEARCH_SOURCE.read_bytes()),
            "auto_check_sha256": sha_json(check), "time_limit_seconds": time_limit_seconds,
            "worker_isolation": "separate process, temporary working directory, restricted imports/builtins",
            "independent_evaluator_ast_sha256": load_existing_evaluation_context()[3],
            "reference_policy": "Only passed to independent evaluator after search",
            "pilot_id": 0, "api_requests_during_search": 0}


def run_puzzle(attempt, puzzle_id, evaluator, problem, reference, allow_evaluation=False,
               time_limit_seconds=TIME_LIMIT_SECONDS):
    inputs, references, hashes = load_inputs()
    if puzzle_id not in range(20):
        raise ValueError(puzzle_id)
    if problem["id"] != puzzle_id:
        raise ValueError("Independent evaluator puzzle ID mismatch")
    expected_candidates = {
        **{f"h{i + 1}": tuple(w.upper() for w in slot) for i, slot in enumerate(inputs[puzzle_id]["horizontal_answers"])},
        **{f"v{i + 1}": tuple(w.upper() for w in slot) for i, slot in enumerate(inputs[puzzle_id]["vertical_answers"])},
    }
    if problem["candidates"] != expected_candidates:
        raise ValueError("Independent evaluator candidate lists do not match paper inputs")
    reference_letters = references[puzzle_id]
    reference_rows = tuple("".join(reference_letters[i:i + 5]).upper()
                           for i in range(0, 25, 5))
    if tuple(reference) != reference_rows:
        raise ValueError("Independent evaluator reference ID mismatch")
    folder = attempt_folder(attempt)
    manifest = evaluation_manifest(attempt, hashes, time_limit_seconds)
    manifest_path = folder / "evaluation_manifest.json"
    if manifest_path.exists() and read_json(manifest_path) != manifest:
        raise RuntimeError("Saved evaluation manifest differs")
    result_path = folder / "puzzles" / f"puzzle_{puzzle_id:04d}.json"
    if result_path.exists():
        result = read_json(result_path)
        if result["manifest_sha256"] != sha_json(manifest):
            raise RuntimeError("Saved puzzle uses incompatible manifest")
        return result
    if not allow_evaluation:
        return {"puzzle_id": puzzle_id, "status": "NOT_RUN"}
    if not manifest_path.exists():
        save_new_json(manifest_path, manifest)
    check = read_json(folder / "auto_check.json")
    work = {"input": inputs[puzzle_id], "folder": str(folder),
            "selections": check["selections"]}
    started = perf_counter()
    try:
        with tempfile.TemporaryDirectory(prefix="cw_paper_search_") as workdir:
            proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "_worker"],
                                  input=json.dumps(work), text=True, capture_output=True,
                                  timeout=time_limit_seconds, check=False, cwd=workdir)
        search_seconds = perf_counter() - started
        if proc.returncode:
            result = {"status": "ERROR", "error": proc.stderr[-4000:] or f"worker exit {proc.returncode}"}
        else:
            result = json.loads(proc.stdout)
    except subprocess.TimeoutExpired:
        search_seconds = perf_counter() - started
        result = {"status": "RESOURCE_LIMITED", "error": "external process time limit"}
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        search_seconds = perf_counter() - started
        result = {"status": "ERROR", "error": f"Worker result: {type(exc).__name__}: {exc}"}
    result.update({"puzzle_id": puzzle_id, "search_seconds": search_seconds,
                   "time_limit_seconds": time_limit_seconds,
                   "manifest_sha256": sha_json(manifest), "saved_at_utc": datetime.now(timezone.utc).isoformat()})
    validation_started = perf_counter()
    if result.get("status") == "GOAL_FOUND":
        try:
            board = board_for_evaluator(result["path"][-1])
            result["board"] = list(board)
            result["evaluation"] = evaluator(board, problem, reference)
        except Exception as exc:
            result["status"] = "ERROR"
            result["error"] = f"Evaluation: {type(exc).__name__}: {exc}"
    result["validation_seconds"] = perf_counter() - validation_started
    save_new_json(result_path, result)
    return result


def summarize():
    rows = []
    for attempt in range(1, 6):
        folder = attempt_folder(attempt)
        calls = []
        prefixes = ["01_successor", "02_goal"] + [p.name.removesuffix("_request.json") for p in sorted(folder.glob("*_feedback_*_request.json"))]
        for prefix in prefixes:
            req = folder / f"{prefix}_request.json"
            resp = folder / f"{prefix}_response.json"
            err = folder / f"{prefix}_error.json"
            if req.exists():
                calls.append((req, resp, err))
        response_records = [read_json(resp) for _, resp, _ in calls if resp.exists()]
        error_records = [read_json(err) for _, _, err in calls if err.exists()]
        usage = [r.get("usage") for r in response_records]
        puzzle_files = [folder / "puzzles" / f"puzzle_{i:04d}.json" for i in range(20)]
        results = [read_json(p) if p.exists() else {"status": "NOT_RUN"} for p in puzzle_files]
        check_path = folder / "auto_check.json"
        check = read_json(check_path) if check_path.exists() else None
        evaluations = [r.get("evaluation") or {} for r in results]
        any_evaluated = any(r["status"] != "NOT_RUN" for r in results)
        rows.append({
            "attempt": attempt, "planned_puzzles": 20,
            "goal_found": sum(r["status"] == "GOAL_FOUND" for r in results),
            "candidate_consistent": sum(e.get("candidate_consistent") is True for e in evaluations),
            "candidate_consistency_accuracy_over_20": sum(e.get("candidate_consistent") is True for e in evaluations) / 20 if any_evaluated else None,
            "exact_reference_boards": sum(e.get("puzzle_correct") is True for e in evaluations),
            "exact_reference_board_accuracy_over_20": sum(e.get("puzzle_correct") is True for e in evaluations) / 20 if any_evaluated else None,
            "letter_accuracy_mean_over_20": sum(e.get("letter_accuracy") or 0 for e in evaluations) / 20 if any_evaluated else None,
            "word_accuracy_mean_over_20": sum(e.get("word_accuracy") or 0 for e in evaluations) / 20 if any_evaluated else None,
            "exhausted": sum(r["status"] == "EXHAUSTED" for r in results),
            "resource_limited": sum(r["status"] == "RESOURCE_LIMITED" for r in results),
            "errors": sum(r["status"] == "ERROR" for r in results),
            "not_run": sum(r["status"] == "NOT_RUN" for r in results),
            "not_evaluated_due_failed_check": sum(r["status"] == "NOT_RUN" for r in results) if check and check["status"] == "FAILED" else 0,
            "source_check": check["status"] if check else "NOT_RUN",
            "source_check_reason": check.get("reason", "") if check else "",
            "pilot_status": results[0]["status"],
            "generation_api_attempts": len(calls), "generation_successful_responses": len(response_records),
            "generation_error_records": len(error_records),
            "generation_ambiguous_attempts": len(calls) - len(response_records) - len(error_records),
            "generation_completion_choices": sum(len(r["body"].get("choices") or []) for r in response_records),
            "generation_input_tokens": sum((u or {}).get("prompt_tokens", 0) for u in usage),
            "generation_output_tokens": sum((u or {}).get("completion_tokens", 0) for u in usage),
            "generation_total_recorded_tokens": sum((u or {}).get("total_tokens", 0) for u in usage),
            "generation_missing_usage": sum(u is None for u in usage) + len(calls) - len(response_records),
            "generation_request_seconds": sum(r["duration_seconds"] for r in response_records + error_records),
            "local_search_seconds": sum(r.get("search_seconds", 0) for r in results),
            "validation_seconds": sum(r.get("validation_seconds", 0) for r in results),
        })
    return rows


def _worker():
    from appendix_a_dfs_key_aligned import dfs
    work = json.loads(sys.stdin.read())
    folder = Path(work["folder"])
    functions = []
    def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name.split(".")[0] not in SAFE_IMPORTS:
            raise ImportError(f"Generated code import blocked: {name}")
        return builtins.__import__(name, globals, locals, fromlist, level)
    safe_builtins = {name: getattr(builtins, name) for name in SAFE_BUILTIN_NAMES}
    safe_builtins["__import__"] = safe_import
    for item in work["selections"]:
        namespace = {"__name__": f"paper_{item['prefix']}", "__builtins__": safe_builtins}
        code = (folder / item["source_file"]).read_text(encoding="utf-8")
        if sha_bytes(code.encode()) != item["source_sha256"]:
            raise RuntimeError("Generated source hash changed before execution")
        tree = _safe_source_tree(code)
        detected_name, detected_roles = _detect_entrypoint(tree, "successor" if item["prefix"] == "01_successor" else "goal")
        if (detected_name, detected_roles) != (item["entrypoint"], item["parameter_roles"]):
            raise RuntimeError("Generated function detection changed before execution")
        exec(compile(code, item["source_file"], "exec"), namespace)
        functions.append(namespace[item["entrypoint"]])
    successor, goal = functions
    data = work["input"]
    horizontal, vertical = data["horizontal_answers"], data["vertical_answers"]
    initial = [[None] * 5 for _ in range(5)]
    values = {"state": None, "horizontal": horizontal, "vertical": vertical}
    successor_roles, goal_roles = (item["parameter_roles"] for item in work["selections"])
    def wrapped_successor(state):
        values["state"] = state
        return successor(*(values[role] for role in successor_roles))
    def wrapped_goal(state):
        values["state"] = state
        return goal(*(values[role] for role in goal_roles))
    path, expanded, generated = dfs(initial,
                                    wrapped_successor, wrapped_goal)
    print(json.dumps({"status": "GOAL_FOUND" if path is not None else "EXHAUSTED",
                      "path": path, "expanded_states": expanded,
                      "generated_successors": generated}, ensure_ascii=False))


if __name__ == "__main__" and sys.argv[1:] == ["_worker"]:
    _worker()
