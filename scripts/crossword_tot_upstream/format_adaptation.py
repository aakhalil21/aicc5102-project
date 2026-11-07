"""Separate value-label formatting adaptation for the pinned crossword DFS."""

import ast
import contextlib
import importlib.util
import io
import json
import re
from collections import Counter
from pathlib import Path
from unittest.mock import patch

_runner_spec = importlib.util.spec_from_file_location("cw_tot_format_base_runner", Path(__file__).with_name("runner.py"))
upstream = importlib.util.module_from_spec(_runner_spec)
_runner_spec.loader.exec_module(upstream)


ORIGINAL = upstream.ROOT / "results/crosswords/tot/upstream_dfs_reproduction_v1"
RESULTS = upstream.ROOT / "results/crosswords/tot/upstream_dfs_value_format_v1"
EXPERIMENT = "crossword-tot-upstream-dfs-value-format-v1"
LABELS = frozenset(("sure", "maybe", "impossible"))
LABEL_PATTERN = r"(sure|maybe|impossible)"
POLICY = (
    "Only n=1 evaluator replies: extract an unambiguous sure/maybe/impossible "
    "label anchored at the start, start of the final line, end of a sentence, "
    "or immediately after an opening clue colon. Reject example/list headings, "
    "negated or quoted label words, and conflicting labels. Return an accepted lowercase label "
    "to the unchanged upstream parser. Preserve raw text. Ambiguous or "
    "unmatched replies remain unchanged. n=8 proposals are untouched."
)


def _matches(text):
    last = text.strip().splitlines()[-1].strip() if text.strip() else ""
    patterns = (
        (r"^\s*(?:\*\*)?" + LABEL_PATTERN + r"\b", text),
        (r"^(?:\*\*)?" + LABEL_PATTERN + r"\b", last),
        (r"(?:[.!?]\s+|\n\s*)(?:\*\*)?" + LABEL_PATTERN +
         r"\b(?:\*\*)?[.!?]?(?:\*\*)?\s*$", text),
        (r"^.{0,100}:\s*(?:\*\*)?" + LABEL_PATTERN + r"\b", text),
    )
    matches = []
    for pattern, subject in patterns:
        found = re.search(pattern, subject, re.IGNORECASE | re.DOTALL)
        if found:
            matches.append(found.group(1).lower())
    return matches


def normalize_value(text):
    """Return (upstream-visible text, label or None), with no semantic guessing."""
    if not isinstance(text, str):
        return text, None
    # An anchored word is not a verdict when the reply itself negates or quotes it.
    # Reject the whole reply rather than infer which occurrence the model intended.
    if re.match(r"^\s*(?:(?:for|quoted)\s+)?(?:example|examples|labels|possible outputs)\s*:",
                text, re.IGNORECASE):
        return text, None
    if re.search(r"\b(?:not|never|no|cannot|can't|isn't|wasn't|without)\b"
                 r"(?:[\W_]+\w+){0,3}[\W_]+(?:sure|maybe|impossible)\b", text,
                 re.IGNORECASE):
        return text, None
    if re.search(r"[\"'“”‘’`]\s*(?:sure|maybe|impossible)\s*[\"'“”‘’`]", text,
                 re.IGNORECASE):
        return text, None
    candidates = set(_matches(text))
    all_label_words = {word.lower() for word in re.findall(r"\b(?:sure|maybe|impossible)\b", text, re.IGNORECASE)}
    if len(candidates) != 1 or len(all_label_words) != 1:
        return text, None
    label = next(iter(candidates))
    return label, label


def _source_index():
    index = {}
    for request_path in sorted((ORIGINAL / "puzzle_00/calls").glob("call_*/request.json")):
        request = upstream.read_json(request_path)
        key = upstream.json_sha([request["config"], request["api_kwargs"]])
        if key in index:
            raise RuntimeError("Original pilot has duplicate request payloads; reuse ambiguous")
        response_path = request_path.parent / "response.json"
        error_path = request_path.parent / "error.json"
        if response_path.exists() == error_path.exists():
            raise RuntimeError("Original pilot call has missing or conflicting outcome")
        index[key] = (request_path, response_path if response_path.exists() else error_path)
    return index


def _lookup(config, prompt, n, stop):
    payload = upstream.api_kwargs(config, prompt, n, stop)
    key = upstream.json_sha([upstream.public_config(config), payload])
    return _source_index().get(key)


def _value_record(folder, raw_text, visible_text, label):
    path = folder / "formatting.json"
    record = {"policy_sha256": upstream.sha(POLICY.encode()),
              "raw_text_sha256": upstream.sha(raw_text.encode()),
              "upstream_visible_text": visible_text,
              "label": label,
              "status": "normalized" if label is not None else "unchanged_unrecognized"}
    if path.exists():
        if upstream.read_json(path) != record:
            raise RuntimeError("Saved formatting record differs")
    else:
        upstream.save_new(path, record)
    return record


def _verify_reused_call(folder, source):
    """Check a resumed linked call against its exact original request and outcome."""
    request_path = folder / "request.json"
    if not request_path.exists():
        return
    saved_request = upstream.read_json(request_path)
    for name in ("response.json", "error.json"):
        adapted_path = folder / name
        if not adapted_path.exists():
            continue
        adapted_record = upstream.read_json(adapted_path)
        if not adapted_record.get("reused_from"):
            continue
        if source is None:
            raise RuntimeError("Linked call no longer matches an original request")
        original_request_path, original_outcome_path = source
        if original_outcome_path.name != name:
            raise RuntimeError("Linked call outcome type differs from original")
        link = str(original_outcome_path.relative_to(upstream.ROOT)).replace("\\", "/")
        original_request = upstream.read_json(original_request_path)
        original_record = upstream.read_json(original_outcome_path)
        if (adapted_record["reused_from"] != link
                or adapted_record["source_request_sha256"] != upstream.json_sha(original_request)
                or original_record["request_sha256"] != upstream.json_sha(original_request)
                or adapted_record["request_sha256"] != upstream.json_sha(saved_request)):
            raise RuntimeError("Linked call request provenance mismatch")
        digest = upstream.sha(original_outcome_path.read_bytes())
        key = "source_response_sha256" if name == "response.json" else "source_error_sha256"
        if adapted_record.get(key) != digest:
            raise RuntimeError("Linked call source outcome changed")


class FormattingTransport(upstream.RecordingTransport):
    """Reuse exact saved original payloads; never resend its timeout."""

    def _lookup(self, prompt, n, stop):
        return _lookup(self.config, prompt, n, stop)

    def __call__(self, prompt, model="gpt-4", temperature=0.7,
                 max_tokens=1000, n=1, stop=None):
        if (model != "gpt-4" or temperature != 0.7 or max_tokens != 1000
                or stop is not None or n not in (1, 8)):
            raise upstream.SystematicFailure("Unexpected pinned upstream model request shape")
        call_index = self.cursor
        folder = self.folder / f"call_{call_index:06d}"
        source = self._lookup(prompt, n, stop)
        _verify_reused_call(folder, source)
        if not (folder / "request.json").exists():
            if source is not None:
                source_request_path, outcome_path = source
                request = {"experiment": upstream.EXPERIMENT, "puzzle_id": self.puzzle_id,
                           "upstream_index": self.puzzle_id * 5, "call_index": call_index,
                           "upstream_arguments": {"model": model, "temperature": temperature,
                                                  "max_tokens": max_tokens, "n": n, "stop": stop},
                           "config": upstream.public_config(self.config),
                           "api_kwargs": upstream.api_kwargs(self.config, prompt, n, stop)}
                upstream.save_new(folder / "request.json", request)
                link = str(outcome_path.relative_to(upstream.ROOT)).replace("\\", "/")
                if outcome_path.name == "error.json":
                    error = upstream.read_json(outcome_path)
                    if error["request_sha256"] != upstream.json_sha(upstream.read_json(source_request_path)):
                        raise RuntimeError("Original saved error provenance mismatch")
                    upstream.save_new(folder / "error.json", {
                        "status": "error", "request_sha256": upstream.json_sha(request),
                        "classification": error["classification"],
                        "type": error["type"], "message": error["message"],
                        "duration_seconds": 0.0, "reused_from": link,
                        "source_request_sha256": upstream.json_sha(upstream.read_json(source_request_path)),
                        "source_error_sha256": upstream.sha(outcome_path.read_bytes())})
                else:
                    original = upstream.read_json(outcome_path)
                    raw_path = outcome_path.parent / "raw_response.txt"
                    raw = raw_path.read_text(encoding="utf-8")
                    if (original["request_sha256"] != upstream.json_sha(upstream.read_json(source_request_path))
                            or original["raw_sha256"] != upstream.sha(raw.encode())
                            or original["body"] != json.loads(raw)):
                        raise RuntimeError("Original saved response integrity mismatch")
                    upstream.save_new(folder / "raw_response.txt", raw, raw=True)
                    upstream.save_new(folder / "response.json", {
                        "status": "ok", "request_sha256": upstream.json_sha(request),
                        "raw_sha256": upstream.sha(raw.encode()), "body": original["body"],
                        "returned_model": original.get("returned_model"),
                        "usage": original.get("usage"), "duration_seconds": 0.0,
                        "reused_from": link,
                        "source_request_sha256": upstream.json_sha(upstream.read_json(source_request_path)),
                        "source_response_sha256": upstream.sha(outcome_path.read_bytes())})
        texts = super().__call__(prompt, model=model, temperature=temperature,
                                 max_tokens=max_tokens, n=n, stop=stop)
        if n != 1:
            return texts
        visible, label = normalize_value(texts[0])
        _value_record(folder, texts[0], visible, label)
        return [visible]


def _cost(folder):
    calls = sorted((folder / "calls").glob("call_*/request.json"))
    records = []
    for request_path in calls:
        response = request_path.parent / "response.json"
        error = request_path.parent / "error.json"
        records.append((upstream.read_json(response) if response.exists() else None,
                        upstream.read_json(error) if error.exists() else None))
    new_response = [r for r, _ in records if r and not r.get("reused_from")]
    new_error = [e for _, e in records if e and not e.get("reused_from")]
    reused_response = [r for r, _ in records if r and r.get("reused_from")]
    reused_error = [e for _, e in records if e and e.get("reused_from")]
    ambiguous = sum(r is None and e is None for r, e in records)
    usage = [r.get("usage") for r in new_response]
    return {"api_attempts": len(new_response) + len(new_error) + ambiguous,
            "successful_responses": len(new_response), "error_records": len(new_error),
            "ambiguous_attempts": ambiguous,
            "generated_completions": sum(len(r["body"].get("choices") or []) for r in new_response),
            "input_tokens": sum((u or {}).get("prompt_tokens", 0) for u in usage),
            "output_tokens": sum((u or {}).get("completion_tokens", 0) for u in usage),
            "total_recorded_tokens": sum((u or {}).get("total_tokens", 0) for u in usage),
            "missing_usage": sum(u is None for u in usage) + len(new_error) + ambiguous,
            "summed_request_seconds": sum(r["duration_seconds"] for r in new_response + new_error),
            "logical_calls": len(calls),
            "reused_saved_responses": len(reused_response),
            "reused_saved_errors": len(reused_error),
            "reused_completion_choices": sum(len(r["body"].get("choices") or []) for r in reused_response)}


def _diagnostics(folder, namespace):
    diagnostic = _ORIGINAL_DIAGNOSTICS(folder, namespace)
    normalized = [upstream.read_json(p) for p in sorted((folder / "calls").glob("call_*/formatting.json"))]
    diagnostic["raw_upstream_recognized_value_labels"] = diagnostic["recognized_value_labels"]
    diagnostic["normalized_value_labels"] = sum(item["label"] in LABELS for item in normalized)
    diagnostic["unrecognized_after_normalization"] = sum(item["label"] is None for item in normalized)
    diagnostic["recognized_value_labels"] = diagnostic["normalized_value_labels"]
    diagnostic["unrecognized_value_labels"] = diagnostic["unrecognized_after_normalization"]
    return diagnostic


_ORIGINAL_MANIFEST = upstream.manifest
_ORIGINAL_DIAGNOSTICS = upstream._call_diagnostics
_ORIGINAL_CLASSIFY_ERROR = upstream.classify_error
_ORIGINAL_RUN_ONE = upstream.run_one


def _provider_error_fields(value):
    """Read the provider's structured code/type, including a saved SDK error."""
    body = getattr(value, "body", None)
    if not isinstance(body, dict):
        message = value if isinstance(value, str) else str(value)
        if not message.startswith("Error code: 400 - "):
            return {}
        try:
            body = ast.literal_eval(message.partition(" - ")[2])
        except (SyntaxError, ValueError):
            return {}
    if not isinstance(body, dict):
        return {}
    fields = body.get("error", body)
    return fields if isinstance(fields, dict) else {}


def _is_provider_prompt_rejection(value):
    fields = _provider_error_fields(value)
    return fields.get("code") == "invalid_prompt" and fields.get("type") == "invalid_request_error"


def _classify_error(exc):
    if getattr(exc, "status_code", None) == 400 and _is_provider_prompt_rejection(exc):
        return "PROMPT_REJECTION"
    return _ORIGINAL_CLASSIFY_ERROR(exc)


def _continuation(puzzle_id):
    folder = RESULTS / f"puzzle_{puzzle_id:02d}"
    path = folder / "continuation.json"
    if not path.exists():
        return None
    record = upstream.read_json(path)
    call_index = record.get("call_index")
    if not isinstance(call_index, int) or call_index < 0:
        raise RuntimeError("Invalid prompt-rejection continuation call index")
    call = folder / "calls" / f"call_{call_index:06d}"
    result_path, request_path, error_path, cache_path = (
        folder / "result.json", call / "request.json", call / "error.json", folder / "cache_after.json")
    expected = {"saved_result_sha256": upstream.sha(result_path.read_bytes()),
                "saved_request_sha256": upstream.sha(request_path.read_bytes()),
                "saved_error_sha256": upstream.sha(error_path.read_bytes()),
                "saved_cache_sha256": upstream.sha(cache_path.read_bytes())}
    if any(record.get(key) != digest for key, digest in expected.items()):
        raise RuntimeError("Prompt-rejection continuation source record changed")
    result, request, error = (upstream.read_json(p) for p in (result_path, request_path, error_path))
    if (record.get("puzzle_id") != puzzle_id or record.get("historical_status") != "SYSTEMATIC_STOP"
            or record.get("effective_status") != "PROMPT_REJECTION"
            or record.get("provider_error_code") != "invalid_prompt"
            or record.get("provider_error_type") != "invalid_request_error"
            or result["status"] != "SYSTEMATIC_STOP" or error["classification"] != "SYSTEMATIC_PARAMETER"
            or request["puzzle_id"] != puzzle_id or request["call_index"] != call_index
            or error["request_sha256"] != upstream.json_sha(request)
            or not error["message"].startswith("Error code: 400 - ")
            or not _is_provider_prompt_rejection(error["message"])):
        raise RuntimeError("Saved failure is not the explicit provider invalid_prompt rejection")
    return record


def _effective_result(result):
    record = _continuation(result["puzzle_id"])
    if record is None:
        return result
    saved = upstream.read_json(RESULTS / f"puzzle_{result['puzzle_id']:02d}" / "result.json")
    if result != saved:
        raise RuntimeError("Prompt-rejection continuation result differs from saved result")
    effective = dict(result)
    effective["historical_status"] = result["status"]
    effective["status"] = record["effective_status"]
    effective["continuation_record"] = "continuation.json"
    return effective


def _adapted_run_one(puzzle_id, config, client=None):
    return _effective_result(_ORIGINAL_RUN_ONE(puzzle_id, config, client))


def _manifest(config):
    value = _ORIGINAL_MANIFEST(config)
    original_pilot = ORIGINAL / "puzzle_00/result.json"
    value["format_adaptation"] = {
        "name": EXPERIMENT, "policy": POLICY,
        "policy_sha256": upstream.sha(POLICY.encode()),
        "original_pilot_result_sha256": upstream.sha(original_pilot.read_bytes()),
        "proposal_policy": "unchanged", "prompt_policy": "unchanged",
        "value_prompt_policy": "unchanged",
        "prior_response_reuse": "Exact config and API payload only; original timeout is linked, never resent",
    }
    return value


def _require_compatibility(config):
    original_manifest = upstream.read_json(ORIGINAL / "manifest.json")
    if original_manifest["config"] != upstream.public_config(config):
        raise RuntimeError("Original compatibility/pilot configuration differs")
    record = upstream.read_json(ORIGINAL / "compatibility/response.json")
    upstream._extract_choices(record["body"], 8)
    upstream.ensure_manifest(config)


@contextlib.contextmanager
def _isolated():
    with patch.object(upstream, "RESULTS", RESULTS), \
         patch.object(upstream, "EXPERIMENT", EXPERIMENT), \
         patch.object(upstream, "RecordingTransport", FormattingTransport), \
         patch.object(upstream, "manifest", _manifest), \
         patch.object(upstream, "require_compatibility", _require_compatibility), \
         patch.object(upstream, "_puzzle_cost", _cost), \
         patch.object(upstream, "_call_diagnostics", _diagnostics), \
         patch.object(upstream, "classify_error", _classify_error), \
         patch.object(upstream, "run_one", _adapted_run_one):
        yield


def pilot(config, client=None):
    with _isolated():
        return upstream.pilot(config, client)


def batch(config, client=None):
    with _isolated():
        return upstream.batch(config, client)


def summary():
    with _isolated():
        result = upstream.summary()
        for row in result["rows"]:
            record = _continuation(row["puzzle_id"])
            if record is not None:
                if row["status"] != "SYSTEMATIC_STOP":
                    raise RuntimeError("Prompt-rejection continuation summary status changed")
                row["historical_status"] = row["status"]
                row["status"] = "PROMPT_REJECTION"
                row["continuation_record"] = "continuation.json"
                result["systematic_stops"] -= 1
                result["prompt_rejections"] += 1
        result["format_adaptation"] = POLICY
        result["reused_original_responses"] = sum((r.get("cost") or {}).get("reused_saved_responses", 0) for r in result["rows"])
        result["reused_original_errors"] = sum((r.get("cost") or {}).get("reused_saved_errors", 0) for r in result["rows"])
        return result


class NewCallNeeded(RuntimeError):
    pass


def offline_audit():
    """Read-only original replay and adapted replay until first new prompt."""
    original = upstream.read_json(ORIGINAL / "puzzle_00/result.json")
    config = upstream.config_from_env()
    if upstream.read_json(ORIGINAL / "manifest.json")["config"] != upstream.public_config(config):
        raise RuntimeError("Saved pilot configuration differs")
    labels = Counter()
    raw_recognized = 0
    value_examples = []
    for request_path in sorted((ORIGINAL / "puzzle_00/calls").glob("call_*/request.json")):
        req = upstream.read_json(request_path)
        if req["api_kwargs"]["n"] != 1:
            continue
        record = upstream.read_json(request_path.parent / "response.json")
        raw = (request_path.parent / "raw_response.txt").read_text(encoding="utf-8")
        if record["raw_sha256"] != upstream.sha(raw.encode()) or record["body"] != json.loads(raw):
            raise RuntimeError("Saved value response integrity mismatch")
        text = record["body"]["choices"][0]["message"]["content"]
        upstream_last = text.split("\n")[-1].strip()
        raw_recognized += upstream_last in LABELS
        visible, label = normalize_value(text)
        labels[label] += 1
        if len(value_examples) < 5 or label == "impossible" and not any(x["adapted_label"] == "impossible" for x in value_examples):
            value_examples.append({"call": request_path.parent.name,
                                   "raw": text[:450], "upstream_last_line": upstream_last,
                                   "adapted_label": label})
    transport = upstream.RecordingTransport(config, 0, client=None)
    Env, code = upstream._install_sources(transport)
    env = Env()
    env.reset(0)
    infos = []
    original_failure = None
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            code["dfs"](env, [], infos, upstream.SEARCH_LIMIT,
                        prune=True, max_per_state=upstream.MAX_PER_STATE)
        except upstream.OperationalFailure as exc:
            original_failure = str(exc)
    original_replay = {"call_positions": transport.cursor,
                       "infos_identical": infos == original["infos"],
                       "caches_identical": upstream._cache_snapshot(env) == upstream.read_json(ORIGINAL / "puzzle_00/cache_after.json"),
                       "all_upstream_counts_zero": all(not any(x["count"].values()) for x in infos),
                       "saved_failure": original_failure}

    class ReadOnlyTransport:
        def __init__(self):
            self.calls = 0
            self.reused = 0
            self.first_new = None

        def __call__(self, prompt, model="gpt-4", temperature=0.7, max_tokens=1000, n=1, stop=None):
            self.calls += 1
            source = _lookup(config, prompt, n, stop)
            if source is None:
                self.first_new = {"n": n, "prompt_sha256": upstream.sha(prompt.encode()),
                                  "prompt_excerpt": prompt[-250:]}
                raise NewCallNeeded("Adapted search reached a new prompt; no request sent")
            _, outcome = source
            if outcome.name == "error.json":
                raise upstream.OperationalFailure("Original saved timeout reached; not resent")
            record = upstream.read_json(outcome)
            raw = (outcome.parent / "raw_response.txt").read_text(encoding="utf-8")
            if record["raw_sha256"] != upstream.sha(raw.encode()) or record["body"] != json.loads(raw):
                raise RuntimeError("Original saved response integrity mismatch")
            texts = upstream._extract_choices(record["body"], n)
            self.reused += 1
            return [normalize_value(texts[0])[0]] if n == 1 else texts

    adapted_transport = ReadOnlyTransport()
    AdaptedEnv, adapted_code = upstream._install_sources(adapted_transport)
    adapted_env = AdaptedEnv()
    adapted_env.reset(0)
    adapted_infos = []
    stop_reason = None
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            adapted_code["dfs"](adapted_env, [], adapted_infos, upstream.SEARCH_LIMIT,
                                prune=True, max_per_state=upstream.MAX_PER_STATE)
        except (NewCallNeeded, upstream.OperationalFailure) as exc:
            stop_reason = str(exc)
    return {"original_pilot_status": original["status"],
            "original_pilot_gate": original["diagnostics"]["batch_gate"],
            "original_pilot_exact_board_seen": original["independent_evaluation"]["exact_board"],
            "value_responses": sum(labels.values()), "upstream_recognized": raw_recognized,
            "strict_format_labels": dict(labels), "examples": value_examples,
            "original_replay": original_replay,
            "adapted_read_only_replay": {"saved_responses_reused": adapted_transport.reused,
                                         "call_positions": adapted_transport.calls,
                                         "visited_states_before_stop": len(adapted_infos),
                                         "counts": [x["count"] for x in adapted_infos],
                                         "first_new_request": adapted_transport.first_new,
                                         "stop_reason": stop_reason},
            "original_timeout": upstream.read_json(ORIGINAL / "puzzle_00/calls/call_000041/error.json")}
