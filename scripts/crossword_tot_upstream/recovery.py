"""Separate, bounded recovery of saved transient crossword ToT failures."""

import contextlib
import importlib.util
import io
import re
import time
from pathlib import Path
from unittest.mock import patch

_spec = importlib.util.spec_from_file_location("cw_tot_recovery_format", Path(__file__).with_name("format_adaptation.py"))
adapted = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(adapted)
upstream = adapted.upstream

INITIAL = adapted.RESULTS
RESULTS = upstream.ROOT / "results/crosswords/tot/upstream_dfs_value_format_recovery_v1"
EXPERIMENT = "crossword-tot-upstream-dfs-value-format-recovery-v1"
ELIGIBLE_IDS = (3, 4, 6, 7, 10, 11, 15, 16, 17)
MAX_ATTEMPTS = 2
BACKOFF_SECONDS = 2
TIMEOUT_SECONDS = upstream.SDK_TIMEOUT_SECONDS  # 120, unchanged from the initial arm.
COST_KEYS = ("api_attempts", "successful_responses", "error_records", "ambiguous_attempts",
             "generated_completions", "input_tokens", "output_tokens", "total_recorded_tokens",
             "missing_usage", "summed_request_seconds")


def _initial_result(puzzle_id):
    return upstream.read_json(INITIAL / f"puzzle_{puzzle_id:02d}" / "result.json")


def _failed_call(puzzle_id):
    folder = INITIAL / f"puzzle_{puzzle_id:02d}" / "calls"
    errors = sorted(folder.glob("call_*/error.json"))
    if len(errors) != 1:
        raise RuntimeError(f"Puzzle {puzzle_id} needs exactly one saved error for recovery")
    error_path = errors[0]
    return int(error_path.parent.name.split("_")[1]), error_path


def _transient_error(error):
    if error.get("classification") != "OPERATIONAL":
        return None
    if error.get("type") in ("APITimeoutError", "TimeoutError"):
        return "timeout"
    match = re.match(r"Error code: (\d{3}) - ", error.get("message", ""))
    if match and 500 <= int(match.group(1)) <= 599:
        return "server_error"
    return None


def _initial_cache(puzzle_id):
    if puzzle_id == 0:
        return {"proposal_cache": {}, "value_cache": {}}
    return upstream.read_json(INITIAL / f"puzzle_{puzzle_id-1:02d}" / "cache_after.json")


def _saved_response(request_path):
    request = upstream.read_json(request_path)
    response_path = request_path.parent / "response.json"
    response = upstream.read_json(response_path)
    raw = (request_path.parent / "raw_response.txt").read_bytes()
    if (response["request_sha256"] != upstream.json_sha(request)
            or response["raw_sha256"] != upstream.sha(raw)
            or response["body"] != upstream.read_json(request_path.parent / "raw_response.txt")):
        raise RuntimeError(f"Saved response integrity mismatch: {response_path}")
    texts = upstream._extract_choices(response["body"], request["api_kwargs"]["n"])
    if request["api_kwargs"]["n"] == 1:
        formatted = upstream.read_json(request_path.parent / "formatting.json")
        visible, label = adapted.normalize_value(texts[0])
        if (formatted["policy_sha256"] != upstream.sha(adapted.POLICY.encode())
                or formatted["raw_text_sha256"] != upstream.sha(texts[0].encode())
                or formatted["upstream_visible_text"] != visible or formatted["label"] != label):
            raise RuntimeError(f"Saved value formatting changed: {request_path}")
        return [visible]
    return texts


def diagnose():
    """Read-only audit of every initial failure and its raw saved responses."""
    rows = []
    for puzzle_id in range(20):
        result = _initial_result(puzzle_id)
        if result["status"] == "SEARCH_COMPLETED":
            continue
        call_index, error_path = _failed_call(puzzle_id)
        error = upstream.read_json(error_path)
        request_path = error_path.parent / "request.json"
        request = upstream.read_json(request_path)
        if error["request_sha256"] != upstream.json_sha(request):
            raise RuntimeError(f"Saved error/request mismatch at puzzle {puzzle_id}")
        for path in sorted((INITIAL / f"puzzle_{puzzle_id:02d}" / "calls").glob("call_*/response.json")):
            _saved_response(path.parent / "request.json")
        trace = INITIAL / f"puzzle_{puzzle_id:02d}" / "stdout_trace.txt"
        cache = INITIAL / f"puzzle_{puzzle_id:02d}" / "cache_after.json"
        if not trace.exists() or not cache.exists():
            raise RuntimeError(f"Puzzle {puzzle_id} lacks saved trace/cache")
        kind = _transient_error(error)
        if puzzle_id == 2:
            if not adapted._is_provider_prompt_rejection(error["message"]):
                raise RuntimeError("Saved puzzle 2 rejection differs")
            kind = "provider_prompt_rejection"
        eligible = puzzle_id in ELIGIBLE_IDS and kind in ("timeout", "server_error")
        if puzzle_id in ELIGIBLE_IDS and not eligible:
            raise RuntimeError(f"Expected transient failure changed for puzzle {puzzle_id}")
        status = 400 if kind == "provider_prompt_rejection" else None
        match = re.match(r"Error code: (\d{3}) - ", error["message"])
        if match:
            status = int(match.group(1))
        rows.append({"puzzle_id": puzzle_id, "failed_call": call_index,
                     "n": request["api_kwargs"]["n"], "exception": error["type"],
                     "http_status": status,
                     "provider_code": "invalid_prompt" if puzzle_id == 2 else None,
                     "kind": kind or "other", "visited_states": len(result["infos"]),
                     "successful_responses": result["cost"]["successful_responses"],
                     "api_attempts": result["cost"]["api_attempts"],
                     "recorded_input_tokens": result["cost"]["input_tokens"],
                     "recorded_output_tokens": result["cost"]["output_tokens"],
                     "recorded_total_tokens": result["cost"]["total_recorded_tokens"],
                     "missing_usage": result["cost"]["missing_usage"],
                     "failed_call_has_raw_response": (error_path.parent / "raw_response.txt").exists(),
                     "eligible_for_recovery": eligible})
    return rows


class _SavedStop(RuntimeError):
    pass


def audit_initial_prefix(puzzle_id, config=None):
    """Replay pinned DFS to the saved failure with no network or writes."""
    result = _initial_result(puzzle_id)
    failed_index, error_path = _failed_call(puzzle_id)
    if _transient_error(upstream.read_json(error_path)) is None:
        raise RuntimeError("Only transient saved failures are replayed for recovery")
    calls = INITIAL / f"puzzle_{puzzle_id:02d}" / "calls"

    class ReadOnlyTransport:
        cursor = 0

        def __call__(self, prompt, model="gpt-4", temperature=0.7,
                     max_tokens=1000, n=1, stop=None):
            index = self.cursor
            self.cursor += 1
            request_path = calls / f"call_{index:06d}" / "request.json"
            if not request_path.exists():
                raise RuntimeError(f"Saved replay diverged at puzzle {puzzle_id}, call {index}")
            request = upstream.read_json(request_path)
            expected = upstream.api_kwargs(config, prompt, n, stop)
            if request["api_kwargs"] != expected or request["config"] != upstream.public_config(config):
                raise RuntimeError(f"Saved replay request diverged at puzzle {puzzle_id}, call {index}")
            if index == failed_index:
                if upstream.read_json(error_path)["request_sha256"] != upstream.json_sha(request):
                    raise RuntimeError("Saved failure provenance differs")
                raise _SavedStop()
            return _saved_response(request_path)

    config = config or upstream.config_from_env()
    transport = ReadOnlyTransport()
    Env, code = upstream._install_sources(transport)
    env = Env()
    cache = _initial_cache(puzzle_id)
    env.cache = dict(cache["proposal_cache"])
    env.prompt_status_cache = dict(cache["value_cache"])
    env.reset(puzzle_id * 5)
    infos = []
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            code["dfs"](env, [], infos, upstream.SEARCH_LIMIT,
                        prune=True, max_per_state=upstream.MAX_PER_STATE)
        except _SavedStop:
            pass
        else:
            raise RuntimeError("Saved failure was not reached in offline replay")
    if (transport.cursor != failed_index + 1 or infos != result["infos"]
            or upstream._cache_snapshot(env) != upstream.read_json(
                INITIAL / f"puzzle_{puzzle_id:02d}" / "cache_after.json")):
        raise RuntimeError(f"Saved state/cache replay diverged for puzzle {puzzle_id}")
    return {"puzzle_id": puzzle_id, "calls_verified": transport.cursor,
            "visited_states_verified": len(infos), "cache_verified": True}


def manifest(config):
    initial_manifest = upstream.read_json(INITIAL / "manifest.json")
    if initial_manifest["config"] != upstream.public_config(config):
        raise RuntimeError("Recovery configuration differs from initial experiment")
    return {"experiment": EXPERIMENT,
            "initial_manifest_sha256": upstream.sha((INITIAL / "manifest.json").read_bytes()),
            "recovery_source_sha256": {
                name: upstream.sha(Path(__file__).with_name(name).read_bytes())
                for name in ("recovery.py", "format_adaptation.py", "runner.py")},
            "initial_result_sha256": {str(i): upstream.sha(
                (INITIAL / f"puzzle_{i:02d}" / "result.json").read_bytes()) for i in range(20)},
            "format_policy_sha256": upstream.sha(adapted.POLICY.encode()),
            "eligible_ids": list(ELIGIBLE_IDS), "max_recovery_attempts_per_puzzle": MAX_ATTEMPTS,
            "sdk_retries": 0, "sdk_timeout_seconds": TIMEOUT_SECONDS,
            "backoff_seconds_between_attempts": BACKOFF_SECONDS,
            "search_settings": initial_manifest["executable_settings"],
            "request_settings": initial_manifest["azure_adaptations"],
            "cache_policy": "Start from saved previous-puzzle initial-arm cache; replay exact saved responses through pinned DFS",
            "cost_policy": "Count only newly sent recovery calls; linked replay is zero new API cost"}


def ensure_manifest(config):
    expected = manifest(config)
    path = RESULTS / "manifest.json"
    if path.exists():
        if upstream.read_json(path) != expected:
            raise RuntimeError("Recovery manifest changed; do not mix attempts")
    else:
        upstream.save_new(path, expected)


def _attempt_folder(puzzle_id, attempt):
    return RESULTS / f"attempt_{attempt:02d}" / f"puzzle_{puzzle_id:02d}"


def _source_calls(puzzle_id, attempt):
    """Replay prior successful call positions; never replay a saved error."""
    if attempt == 1:
        folder = INITIAL / f"puzzle_{puzzle_id:02d}" / "calls"
    else:
        folder = _attempt_folder(puzzle_id, attempt - 1) / "calls"
    source = {}
    failed_request = None
    for request_path in sorted(folder.glob("call_*/request.json")):
        index = int(request_path.parent.name.split("_")[1])
        response = request_path.parent / "response.json"
        error = request_path.parent / "error.json"
        if response.exists() and not error.exists():
            source[index] = (request_path, response)
        elif error.exists():
            saved_error = upstream.read_json(error)
            if saved_error["request_sha256"] != upstream.json_sha(upstream.read_json(request_path)):
                raise RuntimeError("Prior failed request provenance differs")
            failed_request = request_path
            break
        else:
            raise RuntimeError("Ambiguous prior recovery request; no automatic retry")
    if sorted(source) != list(range(len(source))):
        raise RuntimeError("Saved recovery response prefix is not contiguous")
    if failed_request is None or int(failed_request.parent.name.split("_")[1]) != len(source):
        raise RuntimeError("Prior transient failure does not follow the saved response prefix")
    return source, failed_request


class RecoveryTransport(adapted.FormattingTransport):
    def __init__(self, config, puzzle_id, client=None):
        super().__init__(config, puzzle_id, client)
        self.sources, self.failed_request = _source_calls(puzzle_id, _ACTIVE_ATTEMPT)

    def _lookup(self, prompt, n, stop):
        source = self.sources.get(self.cursor)
        if source is None:
            if self.cursor == len(self.sources):
                request = upstream.read_json(self.failed_request)
                if (request["api_kwargs"] != upstream.api_kwargs(self.config, prompt, n, stop)
                        or request["config"] != upstream.public_config(self.config)):
                    raise upstream.SystematicFailure(
                        f"Recovery failed-call request diverged at puzzle {self.puzzle_id}")
            return None
        request = upstream.read_json(source[0])
        if (request["api_kwargs"] != upstream.api_kwargs(self.config, prompt, n, stop)
                or request["config"] != upstream.public_config(self.config)):
            raise upstream.SystematicFailure(
                f"Recovery replay diverged at puzzle {self.puzzle_id}, call {self.cursor}")
        return source


_ACTIVE_ATTEMPT = None
_ORIGINAL_RUN_ONE = upstream.run_one


@contextlib.contextmanager
def _attempt_context(puzzle_id, attempt, config):
    global _ACTIVE_ATTEMPT
    if _ACTIVE_ATTEMPT is not None:
        raise RuntimeError("Nested recovery attempt")
    _ACTIVE_ATTEMPT = attempt
    try:
        attempt_root = RESULTS / f"attempt_{attempt:02d}"
        attempt_manifest = dict(manifest(config))
        attempt_manifest["attempt_number"] = attempt
        with patch.object(upstream, "RESULTS", attempt_root), \
             patch.object(upstream, "EXPERIMENT", EXPERIMENT), \
             patch.object(upstream, "manifest", lambda config: attempt_manifest), \
             patch.object(upstream, "_previous_cache", lambda _: _initial_cache(puzzle_id)), \
             patch.object(upstream, "RecordingTransport", RecoveryTransport), \
             patch.object(upstream, "_puzzle_cost", adapted._cost), \
             patch.object(upstream, "_call_diagnostics", adapted._diagnostics), \
             patch.object(upstream, "classify_error", adapted._classify_error):
            yield
    finally:
        _ACTIVE_ATTEMPT = None


def _attempt_result(puzzle_id, attempt):
    path = _attempt_folder(puzzle_id, attempt) / "result.json"
    return upstream.read_json(path) if path.exists() else None


def _retryable_attempt(result, puzzle_id, attempt):
    if result is None or result["status"] != "OPERATIONAL_FAILURE":
        return False
    if result["cost"].get("ambiguous_attempts"):
        return False
    errors = sorted((_attempt_folder(puzzle_id, attempt) / "calls").glob("call_*/error.json"))
    return len(errors) == 1 and _transient_error(upstream.read_json(errors[0])) is not None


def run(config, client=None, sleep=time.sleep):
    """Paid when uncached. At most two recorded attempts for each transient puzzle."""
    ensure_manifest(config)
    rows = diagnose()
    if [r["puzzle_id"] for r in rows if r["eligible_for_recovery"]] != list(ELIGIBLE_IDS):
        raise RuntimeError("Eligible recovery set changed")
    for puzzle_id in ELIGIBLE_IDS:
        audit_initial_prefix(puzzle_id, config)
    for puzzle_id in ELIGIBLE_IDS:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            prior = _attempt_result(puzzle_id, attempt - 1) if attempt > 1 else None
            if prior is not None:
                if prior["status"] == "SEARCH_COMPLETED":
                    break
                if not _retryable_attempt(prior, puzzle_id, attempt - 1):
                    break
            if attempt > 1 and _attempt_result(puzzle_id, attempt) is None:
                sleep(BACKOFF_SECONDS)
            with _attempt_context(puzzle_id, attempt, config):
                outcome = _ORIGINAL_RUN_ONE(puzzle_id, config, client)
            print(f"Recovery ID {puzzle_id:02d} attempt {attempt}: {outcome['status']}", flush=True)
            if outcome["status"] == "SYSTEMATIC_STOP":
                raise upstream.SystematicFailure("Recovery stopped on authentication or unsupported request")
            if outcome["status"] != "OPERATIONAL_FAILURE":
                break
            if not _retryable_attempt(outcome, puzzle_id, attempt):
                break
    return summary()


def _sum_cost(costs):
    return {key: sum(cost.get(key, 0) for cost in costs) for key in COST_KEYS}


def summary():
    initial = adapted.summary()
    rows = []
    recovery_costs = []
    for puzzle_id in range(20):
        initial_row = initial["rows"][puzzle_id]
        attempts = []
        for attempt in range(1, MAX_ATTEMPTS + 1):
            folder = _attempt_folder(puzzle_id, attempt)
            result = _attempt_result(puzzle_id, attempt)
            if result is None and not folder.exists():
                continue
            cost = adapted._cost(folder)
            recovery_costs.append(cost)
            attempts.append({"attempt": attempt, "status": result["status"] if result else "INTERRUPTED",
                             "result_file": str((folder / "result.json").relative_to(upstream.ROOT)).replace("\\", "/") if result else None,
                             "cost": cost})
        latest = _attempt_result(puzzle_id, attempts[-1]["attempt"]) if attempts and attempts[-1]["result_file"] else None
        status = latest["status"] if latest else initial_row["status"]
        evaluation = latest.get("independent_evaluation") if latest else initial_row["evaluation"]
        if initial_row["status"] == "SEARCH_COMPLETED" or initial_row["status"] == "PROMPT_REJECTION":
            if attempts:
                raise RuntimeError("Completed or provider-rejected initial puzzle has recovery records")
        rows.append({"puzzle_id": puzzle_id, "initial_status": initial_row["status"],
                     "combined_status": status, "recovery_attempts": attempts,
                     "completed_search": status == "SEARCH_COMPLETED",
                     "exact_completed_solution": status == "SEARCH_COMPLETED" and
                                                 (evaluation or {}).get("exact_board") is True,
                     "evaluation": evaluation})
    recovery = _sum_cost(recovery_costs)
    combined = _sum_cost((initial["batch_total_cost_including_pilot_once"], recovery))
    return {"planned_puzzles": 20,
            "completed_search": sum(r["combined_status"] == "SEARCH_COMPLETED" for r in rows),
            "exact_completed_solutions": sum(r["exact_completed_solution"] for r in rows),
            "operational_failures": sum(r["combined_status"] in ("OPERATIONAL_FAILURE", "RESPONSE_FAILURE") for r in rows),
            "prompt_rejections": sum(r["combined_status"] == "PROMPT_REJECTION" for r in rows),
            "not_run": sum(r["combined_status"] == "NOT_RUN" for r in rows),
            "initial_cost": initial["batch_total_cost_including_pilot_once"],
            "recovery_new_cost": recovery, "combined_new_cost": combined,
            "replayed_calls": sum(a["cost"].get("reused_saved_responses", 0)
                                  for row in rows for a in row["recovery_attempts"]),
            "rows": rows}
