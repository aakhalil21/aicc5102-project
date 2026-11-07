"""One explicit feedback revision of crossword ToS attempt 5, with separate records."""

import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import runner
import semantic_audit


FOLDER = runner.RESULTS / "attempt_05_feedback_revision_01"
PREFIX = "01_successor_feedback"
FEEDBACK = (
    "In local evaluation of your successor function, I found a clue-list error. "
    "For an empty 5x5 grid, row 0 has only ['aaaaa'] while row 1 has only "
    "['bbbbb']; each column allows ['abcde', 'bbcde']. Your function returns "
    "a state with 'bbbbb' in row 0, although 'bbbbb' is absent from row 0's "
    "candidate list. Similarly, with column 0 allowing only ['abcde'] and "
    "column 1 containing ['zzzzz'], it can place 'zzzzz' in column 0. "
    "It pools words across rows and columns. Please provide "
    "a corrected successor function that uses horizontal_answers[r] only for "
    "row r and vertical_answers[c] only for column c, including consistency checks."
)


def _request(config):
    original = runner.attempt_folder(5)
    successor_request = runner.read_json(original / "01_successor_request.json")
    goal_request = runner.read_json(original / "02_goal_request.json")
    for request in (successor_request, goal_request):
        if (request["payload"]["model"] != config["AZURE_OPENAI_DEPLOYMENT"]
                or request["endpoint"] != config["AZURE_OPENAI_ENDPOINT"]
                or request["api_version"] != config["AZURE_OPENAI_API_VERSION"]):
            raise RuntimeError("Feedback configuration differs from original attempt 5")
    expected = runner.make_request(5, "goal", config)
    if goal_request != expected:
        raise RuntimeError("Original attempt 5 conversation differs from published initial chain")
    messages = list(goal_request["payload"]["messages"])
    messages.extend([
        {"role": "assistant", "content": runner.response_text(5, "02_goal")},
        {"role": "user", "content": FEEDBACK},
    ])
    return {
        "experiment": "crossword-tos-paper-reproduction-v1-feedback-revision-01",
        "original_attempt": 5,
        "original_successor_response_sha256": runner.read_json(original / "01_successor_response.json")["raw_sha256"],
        "original_goal_response_sha256": runner.read_json(original / "02_goal_response.json")["raw_sha256"],
        "stage": "evaluation_discovered_successor_feedback",
        "observed_fixture": "row 0 permits aaaaa; row 1 permits bbbbb; columns permit abcde or bbcde; bbbbb appears in row 0",
        "source": runner.PAPER_URL,
        "endpoint": config["AZURE_OPENAI_ENDPOINT"],
        "api_version": config["AZURE_OPENAI_API_VERSION"],
        "payload": {"model": config["AZURE_OPENAI_DEPLOYMENT"], "messages": messages},
        "sdk_max_retries": 0,
        "sdk_timeout_seconds": 120,
        "paper_generation_parameters": "unspecified",
        "omitted_parameters": "temperature, top_p, n, max_tokens, max_completion_tokens, seed; effective provider defaults unknown",
    }


def _paths():
    return (FOLDER / f"{PREFIX}_request.json", FOLDER / f"{PREFIX}_response.json",
            FOLDER / f"{PREFIX}_error.json", FOLDER / f"{PREFIX}_raw_response.txt")


def _saved_response(request):
    request_path, response_path, error_path, raw_path = _paths()
    if not request_path.exists():
        if response_path.exists() or error_path.exists() or raw_path.exists():
            raise RuntimeError("Feedback result exists without request")
        return None
    if runner.read_json(request_path) != request:
        raise RuntimeError("Saved feedback request differs; preserve this revision")
    if response_path.exists() and error_path.exists():
        raise RuntimeError("Feedback has both response and error")
    if response_path.exists():
        record = runner.read_json(response_path)
        raw = raw_path.read_text(encoding="utf-8")
        if (record["request_sha256"] != runner.sha_json(request)
                or record["raw_sha256"] != runner.sha_bytes(raw.encode())
                or record["body"] != json.loads(raw)):
            raise RuntimeError("Saved feedback response integrity mismatch")
        return {"status": "saved_response", "record": record}
    if error_path.exists():
        return {"status": "saved_error", "record": runner.read_json(error_path)}
    raise RuntimeError("Feedback request has no result; ambiguous call, no automatic replay")


def generate(client, config):
    """Run exactly one uncached feedback call; cached/error/ambiguous calls never repeat."""
    request = _request(config)
    saved = _saved_response(request)
    if saved is not None:
        return saved
    if client is None:
        raise RuntimeError("Azure client required for an uncached feedback call")
    request_path, response_path, error_path, raw_path = _paths()
    runner.save_new_json(request_path, request)
    started = perf_counter()
    try:
        raw_response = client.with_options(max_retries=0, timeout=120).chat.completions.with_raw_response.create(**request["payload"])
        body_text = raw_response.text if isinstance(raw_response.text, str) else raw_response.text()
        runner.save_new(raw_path, body_text)
        body = json.loads(body_text)
        record = {
            "status": "ok", "request_sha256": runner.sha_json(request),
            "raw_sha256": runner.sha_bytes(body_text.encode()),
            "duration_seconds": perf_counter() - started,
            "returned_model": body.get("model"), "usage": body.get("usage"),
            "request_id": raw_response.headers.get("x-request-id"), "body": body,
            "saved_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        runner.save_new_json(response_path, record)
        return {"status": "new_response", "record": record}
    except Exception as exc:
        if not raw_path.exists() and not response_path.exists():
            runner.save_new_json(error_path, {
                "status": "error", "request_sha256": runner.sha_json(request),
                "duration_seconds": perf_counter() - started,
                "type": type(exc).__name__, "message": str(exc),
                "saved_at_utc": datetime.now(timezone.utc).isoformat(),
            })
        raise


def costs():
    request_path, response_path, error_path, _ = _paths()
    response = runner.read_json(response_path) if response_path.exists() else None
    error = runner.read_json(error_path) if error_path.exists() else None
    usage = (response or {}).get("usage") or {}
    return {
        "api_attempts": int(request_path.exists()),
        "successful_responses": int(response is not None),
        "error_records": int(error is not None),
        "completion_choices": len(response["body"].get("choices") or []) if response else 0,
        "input_tokens": usage.get("prompt_tokens", 0),
        "output_tokens": usage.get("completion_tokens", 0),
        "total_recorded_tokens": usage.get("total_tokens", 0),
        "missing_usage": int(request_path.exists() and not usage),
        "summed_request_seconds": sum(x["duration_seconds"] for x in (response, error) if x),
    }


def check():
    """Inspect feedback source and controlled semantics; never execute a puzzle search."""
    request_path, response_path, error_path, raw_path = _paths()
    report_path = FOLDER / "02_revision_check.json"
    if report_path.exists():
        return runner.read_json(report_path)
    if not request_path.exists() and not response_path.exists() and not error_path.exists():
        return {"revision": "attempt_05_feedback_revision_01", "original_attempt": 5,
                "status": "NOT_GENERATED", "reason": "Run the feedback generation cell first"}
    report = {"revision": "attempt_05_feedback_revision_01", "original_attempt": 5}
    try:
        if not response_path.exists():
            raise ValueError("No successful feedback response; no corrected evaluation")
        saved_request = runner.read_json(request_path)
        saved_config = {
            "AZURE_OPENAI_DEPLOYMENT": saved_request["payload"]["model"],
            "AZURE_OPENAI_ENDPOINT": saved_request["endpoint"],
            "AZURE_OPENAI_API_VERSION": saved_request["api_version"],
        }
        if saved_request != _request(saved_config):
            raise ValueError("Saved feedback conversation differs from the original chain")
        record = runner.read_json(response_path)
        raw = raw_path.read_text(encoding="utf-8")
        if (record["request_sha256"] != runner.sha_json(saved_request)
                or record["raw_sha256"] != runner.sha_bytes(raw.encode())
                or record["body"] != json.loads(raw)):
            raise ValueError("Feedback response integrity mismatch")
        choices = record["body"].get("choices") or []
        if len(choices) != 1 or choices[0].get("index") != 0 or choices[0].get("finish_reason") != "stop":
            raise ValueError("Feedback reply has incomplete or ambiguous choices")
        content = choices[0].get("message", {}).get("content")
        if not isinstance(content, str):
            raise ValueError("Feedback reply has no text content")
        source = runner.extract_python(content)
        source_path = FOLDER / "02_revised_successor_source.py"
        if not source_path.exists():
            runner.save_new(source_path, source)
        elif source_path.read_text(encoding="utf-8") != source:
            raise ValueError("Saved revised source differs from raw reply extraction")
        tree = runner._safe_source_tree(source)
        name, roles = runner._detect_entrypoint(tree, "successor")
        original = runner.read_json(runner.attempt_folder(5) / "auto_check.json")
        if original["status"] != "PASS":
            raise ValueError("Original goal source check is not PASS")
        goal = original["selections"][1]
        goal_path = runner.attempt_folder(5) / goal["source_file"]
        if runner.sha_bytes(goal_path.read_bytes()) != goal["source_sha256"]:
            raise ValueError("Original goal source changed")
        runner._detect_entrypoint(runner._safe_source_tree(goal_path.read_text(encoding="utf-8")), "goal")
        selection = {"prefix": "01_successor", "source_file": str(source_path.resolve()),
                     "source_sha256": runner.sha_bytes(source.encode()),
                     "entrypoint": name, "parameter_roles": roles}
        semantic = semantic_audit.audit(source_path, selection, goal_path, goal)
        report.update({"successor_selection": selection, "reused_original_goal": goal,
                       "semantic_fixtures": semantic})
        defects = [key for key in ("cross_clue_row_example", "cross_clue_column_example",
                                   "changes_filled_letter", "mutates_board_or_candidates",
                                   "accepts_invalid_goal", "rejects_valid_goal",
                                   "rejects_valid_one_cell_completion") if semantic[key]]
        report["status"] = "PASS" if not defects else "SEMANTIC_FAILED"
        report["reason"] = "" if not defects else "Controlled fixture failures: " + ", ".join(defects)
    except (FileNotFoundError, KeyError, ValueError, SyntaxError, RuntimeError, subprocess.TimeoutExpired) as exc:
        report.update({"status": "UNUSABLE", "reason": f"{type(exc).__name__}: {exc}"})
    runner.save_new_json(report_path, report)
    return report


def evaluate(evaluator, problems, references):
    """Run corrected code locally on IDs 0–19 in separate revision records."""
    check_record = check()
    if check_record["status"] != "PASS":
        return {"status": check_record["status"], "reason": check_record["reason"],
                "corrected_puzzles_run": 0, "incremental_feedback_cost": costs()}
    inputs, _, hashes = runner.load_inputs()
    successor = check_record["successor_selection"]
    goal = check_record["reused_original_goal"]
    goal_path = runner.attempt_folder(5) / goal["source_file"]
    manifest = {
        "experiment": "crossword-tos-paper-reproduction-v1-feedback-revision-01",
        "original_attempt": 5, "ids": list(range(20)), "input_hashes": hashes,
        "feedback_request_sha256": runner.sha_json(runner.read_json(_paths()[0])),
        "feedback_response_sha256": runner.read_json(_paths()[1])["raw_sha256"],
        "revision_check_sha256": runner.sha_json(check_record),
        "reused_original_goal_sha256": goal["source_sha256"],
        "search_sha256": runner.sha_bytes(runner.SEARCH_SOURCE.read_bytes()),
        "published_dfs_sha256": runner.sha_bytes(runner.PUBLISHED_SOURCE.read_bytes()),
        "independent_evaluator_ast_sha256": runner.load_existing_evaluation_context()[3],
        "time_limit_seconds": runner.TIME_LIMIT_SECONDS,
        "worker_isolation": "separate process, temporary working directory, restricted imports/builtins",
        "api_requests_during_search": 0,
    }
    manifest_path = FOLDER / "03_evaluation_manifest.json"
    if manifest_path.exists():
        if runner.read_json(manifest_path) != manifest:
            raise RuntimeError("Saved corrected manifest differs")
    else:
        runner.save_new_json(manifest_path, manifest)
    results = []
    for puzzle_id, data in enumerate(inputs):
        result_path = FOLDER / "puzzles" / f"puzzle_{puzzle_id:04d}.json"
        if result_path.exists():
            result = runner.read_json(result_path)
            if result["manifest_sha256"] != runner.sha_json(manifest):
                raise RuntimeError("Saved corrected puzzle uses incompatible manifest")
            results.append(result)
            continue
        if problems[puzzle_id]["id"] != puzzle_id:
            raise RuntimeError("Evaluator ID mismatch")
        expected = {**{f"h{i+1}": tuple(w.upper() for w in slot) for i, slot in enumerate(data["horizontal_answers"])},
                    **{f"v{i+1}": tuple(w.upper() for w in slot) for i, slot in enumerate(data["vertical_answers"])}}
        if problems[puzzle_id]["candidates"] != expected:
            raise RuntimeError("Evaluator candidate mapping mismatch")
        work = {"input": data, "folder": str(FOLDER), "selections": [
            successor, dict(goal, source_file=str(goal_path.resolve()))]}
        started = perf_counter()
        try:
            with tempfile.TemporaryDirectory(prefix="cw_paper_revision_") as cwd:
                proc = subprocess.run([sys.executable, str(Path(runner.__file__).resolve()), "_worker"],
                                      input=json.dumps(work), text=True, capture_output=True,
                                      timeout=runner.TIME_LIMIT_SECONDS, cwd=cwd, check=False)
            result = json.loads(proc.stdout) if proc.returncode == 0 else {
                "status": "ERROR", "error": proc.stderr[-4000:] or f"worker exit {proc.returncode}"}
        except subprocess.TimeoutExpired:
            result = {"status": "RESOURCE_LIMITED", "error": "external process time limit"}
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            result = {"status": "ERROR", "error": f"Worker: {type(exc).__name__}: {exc}"}
        result.update({"puzzle_id": puzzle_id, "search_seconds": perf_counter() - started,
                       "time_limit_seconds": runner.TIME_LIMIT_SECONDS,
                       "manifest_sha256": runner.sha_json(manifest),
                       "saved_at_utc": datetime.now(timezone.utc).isoformat()})
        validation_started = perf_counter()
        if result.get("status") == "GOAL_FOUND":
            try:
                board = runner.board_for_evaluator(result["path"][-1])
                result["board"] = list(board)
                result["evaluation"] = evaluator(board, problems[puzzle_id], references[puzzle_id])
            except Exception as exc:
                result.update({"status": "ERROR", "error": f"Evaluation: {type(exc).__name__}: {exc}"})
        result["validation_seconds"] = perf_counter() - validation_started
        runner.save_new_json(result_path, result)
        results.append(result)
    original = [runner.read_json(runner.attempt_folder(5) / "puzzles" / f"puzzle_{i:04d}.json") for i in range(20)]
    metric = lambda rows, key: sum((r.get("evaluation") or {}).get(key) is True for r in rows)
    summary = {
        "status": "EVALUATED", "planned_puzzles": 20,
        "corrected_puzzles_run": len(results),
        "corrected_goal_found": sum(r["status"] == "GOAL_FOUND" for r in results),
        "corrected_candidate_consistent": metric(results, "candidate_consistent"),
        "corrected_exact_reference_boards": metric(results, "puzzle_correct"),
        "original_attempt5_candidate_consistent": metric(original, "candidate_consistent"),
        "original_attempt5_exact_reference_boards": metric(original, "puzzle_correct"),
        "original_generation_cost": runner.summarize()[4],
        "incremental_feedback_cost": costs(),
        "corrected_local_search_seconds": sum(r.get("search_seconds", 0) for r in results),
    }
    summary_path = FOLDER / "04_summary.json"
    if summary_path.exists():
        if runner.read_json(summary_path) != summary:
            raise RuntimeError("Saved corrected summary differs")
    else:
        runner.save_new_json(summary_path, summary)
    return summary
