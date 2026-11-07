"""Read-only replay and audit of the saved v5 Game24 ToT batch.

No Azure client or environment configuration is loaded. The only output file
is a separate report under reports/, leaving all experimental records intact.
"""

import ast
import collections
import contextlib
import io
import json
import re
import socket
from fractions import Fraction
from pathlib import Path

from scripts.game24_tot_upstream import runner


ROOT = runner.ROOT
DATA = runner.RESULTS
REPORT = ROOT / "reports/game24_tot_v5_offline_diagnosis.json"
FOCUS = {901, 902, 903}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def proposal_kind(line):
    s = line.strip()
    if not s:
        return "blank"
    if re.match(r"(?i)^(?:#+\s*)?(?:input\s*:|possible next steps\b|steps\s*:|remaining(?: numbers)?\s*:|final answer\s*:|answer\s*:\s*$)", s):
        return "heading"
    if re.match(r"^\s*(?:[-*]\s*)?\(?\s*\d+(?:\.\d+)?\s*[+\-*/×÷−]\s*\d+(?:\.\d+)?\s*=\s*-?\d+(?:\.\d+)?\s*\)?\s*\(left:\s*[^)]*\)", s):
        return "step_shaped"
    if re.match(r"(?i)^\s*answer\s*:\s*.+?=\s*24\b", s):
        return "answer_shaped"
    return "other_non_step"


def exact_arithmetic(expression, numbers):
    try:
        seen = []

        def visit(node):
            if isinstance(node, ast.Constant) and type(node.value) is int:
                seen.append(node.value)
                return Fraction(node.value)
            if isinstance(node, ast.BinOp):
                a, b = visit(node.left), visit(node.right)
                if isinstance(node.op, ast.Add):
                    return a + b
                if isinstance(node.op, ast.Sub):
                    return a - b
                if isinstance(node.op, ast.Mult):
                    return a * b
                if isinstance(node.op, ast.Div):
                    return a / b
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
                return -visit(node.operand)
            raise ValueError("unsupported")

        value = visit(ast.parse(expression, mode="eval").body)
        return value == 24 and collections.Counter(seen) == collections.Counter(numbers)
    except (SyntaxError, ValueError, ZeroDivisionError, TypeError):
        return False


def diagnostic_full_expression(line, numbers):
    """Conservative, separately labelled audit; never used for scoring/search."""
    s = (line.replace(r"\times", "*").replace(r"\cdot", "*")
         .replace(r"\div", "/").replace(r"\(", "(").replace(r"\)", ")")
         .replace("×", "*").replace("÷", "/").replace("−", "-").replace("–", "-"))
    if not re.search(r"=\s*24\b", s):
        return None
    for equal in re.finditer("=", s):
        left = s[:equal.start()]
        match = re.search(r"[0-9()+*/.\s-]+$", left)
        if not match:
            continue
        raw = match.group().strip()
        for start, char in enumerate(raw):
            if char not in "0123456789(":
                continue
            expression = raw[start:].strip(" *")
            if exact_arithmetic(expression, numbers):
                return expression
    return None


class SavedCallFailure(Exception):
    pass


class Replay:
    def __init__(self, config):
        self.config = config
        self.idx = None
        self.cursor = 0
        self.records = []
        self.choice_checks = 0
        self.request_checks = 0
        self.n_counts = collections.Counter()
        self.nonsequential_choice_indices = 0

    def start(self, idx):
        self.idx = idx
        self.cursor = 0
        folder = DATA / f"puzzle_{idx:04d}" / "calls"
        requests = sorted(folder.glob("*.request.json"))
        self.records = []
        for request_file in requests:
            result_file = request_file.with_name(request_file.name.replace(".request.json", ".result.json"))
            assert result_file.exists(), request_file
            self.records.append((read(request_file), read(result_file), request_file))

    def __call__(self, prompt, model="gpt-4", temperature=0.7, max_tokens=1000, n=1, stop=None):
        assert self.cursor < len(self.records), (self.idx, self.cursor)
        request, result, path = self.records[self.cursor]
        self.cursor += 1
        assert request["upstream_index"] == self.idx - 1, path
        assert request["call_index"] == self.cursor, path
        assert request["adapter_version"] == runner.ADAPTER_VERSION, path
        assert request["model"] == model == self.config["deployment"], path
        assert request["temperature"] == temperature == 0.7, path
        assert request["legacy_max_tokens"] == max_tokens == 1000, path
        assert request["n"] == n and request["stop"] == stop, path
        assert request["prompt"] == prompt, path
        assert request["api_version"] == self.config["api_version"], path
        assert request["api_kwargs"] == runner.api_kwargs(self.config, prompt, n, stop), path
        self.request_checks += 1
        self.n_counts[n] += 1
        if result["status"] != "ok":
            assert result["status"] == "error", path
            raise SavedCallFailure(result["error_type"])
        assert not result.get("diagnostics"), path
        samples = result["samples"]
        raw_choices = result["raw_response"]["choices"]
        assert len(samples) == len(raw_choices) == n, path
        if [choice["index"] for choice in raw_choices] != list(range(n)):
            self.nonsequential_choice_indices += 1
        for sample, choice in zip(samples, raw_choices):
            assert sample["sample_index"] == choice["index"], path
            assert sample["content"] == choice["message"]["content"], path
            assert sample["finish_reason"] == choice["finish_reason"], path
            assert isinstance(sample["content"], str), path
            self.choice_checks += 1
        return [sample["content"] for sample in samples]


def replay_batch(config, completed):
    transport = Replay(config)
    bfs, task = runner.install_upstream(transport)
    from tot.tasks.game24 import get_current_numbers

    original_proposals = bfs.get_proposals
    original_value = bfs.get_value
    original_values = bfs.get_values
    ctx = {"id": None, "stage": 0, "focus": None}
    cache_origin = {}
    cache_counts = collections.Counter()
    focus = {}
    final_prompt_calls = []
    mismatch = []

    def proposals(task_arg, x, y):
        before = transport.cursor
        remaining = get_current_numbers(y if y else x)
        prompt = task_arg.propose_prompt_wrap(x, y)
        generated = original_proposals(task_arg, x, y)
        assert transport.cursor == before + 1
        request, result, _ = transport.records[before]
        if remaining == "24":
            final_prompt_calls.append((ctx["id"], before + 1))
        if ctx["focus"] is not None:
            ctx["focus"][ctx["stage"]]["proposal_calls"].append({
                "call_index": before + 1, "incoming": y, "remaining": remaining,
                "prompt": prompt, "raw_response": result["samples"][0]["content"],
                "parsed_candidates": generated,
                "parsed_lines": [z[len(y):-1] for z in generated],
            })
        return generated

    def value(task_arg, x, y, n_evaluate_sample, cache_value=True):
        prompt = task_arg.value_prompt_wrap(x, y)
        was_cached = prompt in task_arg.value_cache
        before = transport.cursor
        score = original_value(task_arg, x, y, n_evaluate_sample, cache_value)
        if was_cached:
            assert transport.cursor == before
            origin = cache_origin[prompt]
            if origin[0] != ctx["id"]:
                cache_counts["cross_puzzle_hits"] += 1
            else:
                cache_counts["same_puzzle_hits"] += 1
        else:
            assert transport.cursor == before + 1
            origin = (ctx["id"], before + 1)
            cache_origin[prompt] = origin
            cache_counts["misses"] += 1
        if ctx["focus"] is not None:
            raw = None
            labels = None
            if not was_cached:
                response = transport.records[before][1]
                raw = [sample["content"] for sample in response["samples"]]
                labels = [s.split("\n")[-1] for s in raw]
            ctx["focus"][ctx["stage"]]["value_calls"].append({
                "candidate": y, "value_prompt": prompt, "score": score,
                "source": "cache" if was_cached else "request",
                "origin_id": origin[0], "origin_call_index": origin[1],
                "raw_responses": raw, "parsed_labels": labels,
            })
        return score

    def values(task_arg, x, ys, n_evaluate_sample, cache_value=True):
        scores = original_values(task_arg, x, ys, n_evaluate_sample, cache_value)
        if ctx["focus"] is not None:
            stage = ctx["focus"][ctx["stage"]]
            stage["candidate_scores"] = []
            events = iter(stage["value_calls"])
            seen = set()
            for candidate, score in zip(ys, scores):
                if candidate in seen:
                    source = {"source": "duplicate_zero"}
                else:
                    source = next(events)
                    assert source["candidate"] == candidate
                    seen.add(candidate)
                stage["candidate_scores"].append({"candidate": candidate, "score": score, "evaluation": source})
        ctx["stage"] += 1
        return scores

    bfs.get_proposals = proposals
    bfs.get_value = value
    bfs.get_values = values
    args = runner.upstream_args(config)
    try:
        for idx in range(901, 1001):
            ctx["id"] = idx
            ctx["stage"] = 0
            ctx["focus"] = ([{"stage": j + 1, "proposal_calls": [], "value_calls": []} for j in range(4)]
                            if idx in FOCUS else None)
            transport.start(idx)
            bfs.gpt = transport
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    ys, info = bfs.solve(args, task, idx - 1, to_print=False)
                except SavedCallFailure:
                    assert idx not in completed
                    state = read(DATA / f"puzzle_{idx:04d}" / "state.json")
                    assert state["request_count"] == transport.cursor
                    assert transport.cursor == len(transport.records)
                    continue
            assert idx in completed
            saved = read(DATA / f"puzzle_{idx:04d}" / "result.json")
            assert saved["project_id"] == idx and saved["upstream_index"] == idx - 1
            if ys != saved["ys"] or info != saved["search_info"]:
                mismatch.append(idx)
            assert transport.cursor == len(transport.records), idx
            assert task.get_input(idx - 1) == saved["input"], idx
            assert [task.test_output(idx - 1, y) for y in ys] == saved["upstream_infos"], idx
            nums = list(map(int, saved["input"].split()))
            assert [runner.secondary_exact_audit(y, nums) for y in ys] == saved["secondary_exact_valid"], idx
            if idx in FOCUS:
                for stage, saved_stage in zip(ctx["focus"], info["steps"]):
                    stage["incoming"] = saved_stage["ys"]
                    stage["generated"] = saved_stage["new_ys"]
                    stage["values"] = saved_stage["values"]
                    stage["selected"] = saved_stage["select_new_ys"]
                    stage["selected_remaining"] = [get_current_numbers(y) for y in saved_stage["select_new_ys"]]
                focus[str(idx)] = {"input": saved["input"], "stages": ctx["focus"],
                                   "final_candidates": ys, "upstream_infos": saved["upstream_infos"],
                                   "secondary_exact_valid": saved["secondary_exact_valid"],
                                   "final_zero_reasons": [final_zero_reason(task, idx, y) for y in ys],
                                   "final_answer_prompts_issued": sum(call_id == idx for call_id, _ in final_prompt_calls)}
    finally:
        bfs.get_proposals = original_proposals
        bfs.get_value = original_value
        bfs.get_values = original_values
    return {"request_checks": transport.request_checks, "choice_checks": transport.choice_checks,
            "n_counts": dict(transport.n_counts), "nonsequential_choice_index_calls": transport.nonsequential_choice_indices,
            "trace_divergences": mismatch, "cache_counts": dict(cache_counts),
            "final_prompt_calls": final_prompt_calls, "focus": focus}


def final_zero_reason(task, idx, y):
    expression = y.strip().split("\n")[-1].lower().replace("answer: ", "").split("=")[0]
    found = re.findall(r"\d+", expression)
    expected = re.findall(r"\d+", task.get_input(idx - 1))
    if sorted(found) != sorted(expected):
        return "input_number_multiset_mismatch"
    import sympy
    try:
        if sympy.simplify(expression) != 24:
            return "parsed_expression_not_24"
    except Exception:
        return "expression_parse_error"
    return "upstream_valid"


def aggregate(task, completed):
    from tot.tasks.game24 import get_current_numbers
    counts = collections.Counter()
    affected = collections.defaultdict(set)
    by_stage = collections.Counter()
    full_expression_hits = []
    representative = collections.defaultdict(list)
    for idx in sorted(completed):
        puzzle = DATA / f"puzzle_{idx:04d}"
        saved = read(puzzle / "result.json")
        nums = list(map(int, saved["input"].split()))
        assert task.get_input(idx - 1) == saved["input"]
        parsed_lines = []
        for request_file in sorted((puzzle / "calls").glob("*.request.json")):
            request = read(request_file)
            result = read(request_file.with_name(request_file.name.replace(".request.json", ".result.json")))
            assert result["status"] == "ok"
            counts["completed_requests"] += 1
            usage = result.get("usage") or {}
            counts["prompt_tokens"] += usage.get("prompt_tokens", 0)
            counts["completion_tokens"] += usage.get("completion_tokens", 0)
            if request["n"] == 3:
                counts["evaluation_requests"] += 1
                recognized = 0
                for sample in result["samples"]:
                    counts["evaluation_samples"] += 1
                    label = sample["content"].split("\n")[-1]
                    if label in ("impossible", "likely", "sure"):
                        recognized += 1
                    else:
                        counts["unrecognized_evaluation_labels"] += 1
                        affected["unrecognized_evaluation_labels"].add(idx)
                        if len(representative["unrecognized_evaluation_labels"]) < 6:
                            representative["unrecognized_evaluation_labels"].append({"id": idx, "call": request["call_index"], "raw": sample["content"], "parsed_label": label})
                    expr = diagnostic_full_expression(sample["content"], nums)
                    if expr:
                        counts["evaluator_responses_with_full_expression"] += 1
                        affected["evaluator_responses_with_full_expression"].add(idx)
                if recognized == 0:
                    counts["evaluation_requests_all_labels_unrecognized"] += 1
            else:
                assert request["n"] == 1
                counts["proposal_requests"] += 1
                raw = result["samples"][0]["content"]
                lines = raw.split("\n")
                parsed_lines.extend(lines)
                for line in lines:
                    kind = proposal_kind(line)
                    counts["proposal_lines"] += 1
                    counts["proposal_" + kind] += 1
                    affected["proposal_" + kind].add(idx)
                    if kind in ("heading", "blank", "other_non_step") and len(representative[kind]) < 5:
                        representative[kind].append({"id": idx, "call": request["call_index"], "line": line})
                    expr = diagnostic_full_expression(line, nums)
                    if expr:
                        full_expression_hits.append({"id": idx, "call": request["call_index"], "line": line, "expression": expr})
        assert len(parsed_lines) == sum(len(s["new_ys"]) for s in saved["search_info"]["steps"]), idx
        for stage in saved["search_info"]["steps"]:
            level = stage["step"] + 1
            counts["rounds"] += 1
            by_stage[f"stage_{level}_rounds"] += 1
            if all(value == 0 for value in stage["values"]):
                counts["all_zero_score_rounds"] += 1
                affected["all_zero_score_rounds"].add(idx)
                by_stage[f"stage_{level}_all_zero_rounds"] += 1
            if all(value < 1 for value in stage["values"]):
                counts["rounds_without_likely_or_sure_score"] += 1
                affected["rounds_without_likely_or_sure_score"].add(idx)
                by_stage[f"stage_{level}_without_likely_or_sure_score"] += 1
            counts["generated_candidates"] += len(stage["new_ys"])
            counts["selected_candidates"] += len(stage["select_new_ys"])
            for candidate, value in zip(stage["new_ys"], stage["values"]):
                if get_current_numbers(candidate) == "24":
                    counts["generated_remaining_24"] += 1
                    by_stage[f"stage_{level}_generated_remaining_24"] += 1
                    affected["generated_remaining_24"].add(idx)
                    if value == 0:
                        counts["generated_remaining_24_scored_zero"] += 1
            for candidate in stage["select_new_ys"]:
                if get_current_numbers(candidate) == "24":
                    counts["selected_remaining_24"] += 1
                    by_stage[f"stage_{level}_selected_remaining_24"] += 1
                    affected["selected_remaining_24"].add(idx)
                prefix = next((y for y in sorted(stage["ys"], key=len, reverse=True) if candidate.startswith(y) and candidate.endswith("\n")), None)
                assert prefix is not None
                line = candidate[len(prefix):-1]
                kind = proposal_kind(line)
                counts["selected_" + kind] += 1
                affected["selected_" + kind].add(idx)
        for y in saved["ys"]:
            reason = final_zero_reason(task, idx, y)
            counts["final_" + reason] += 1
            affected["final_" + reason].add(idx)
            last_line = y.strip().split("\n")[-1]
            if last_line.lower().startswith("answer:"):
                counts["final_last_line_answer_prefix"] += 1
            if diagnostic_full_expression(last_line, nums):
                counts["final_last_line_with_full_expression"] += 1
            if any(diagnostic_full_expression(line, nums) for line in y.split("\n")):
                counts["final_string_with_embedded_full_expression"] += 1
                affected["final_string_with_embedded_full_expression"].add(idx)
    return {"counts": dict(counts), "affected_puzzles": {key: len(value) for key, value in affected.items()},
            "by_stage": dict(by_stage), "full_expression_hits": full_expression_hits,
            "examples": dict(representative)}


def main():
    # An attempted socket connection fails even if a future import tries one.
    original_connect = socket.socket.connect
    def deny_network(self, address):
        raise RuntimeError("Network disabled during saved-call diagnosis")
    socket.socket.connect = deny_network
    try:
        saved_manifest = read(DATA / "manifest.json")
        config = saved_manifest["settings"]
        assert runner.manifest(config) == saved_manifest
        completed = {idx for idx in range(901, 1001) if (DATA / f"puzzle_{idx:04d}" / "result.json").exists()}
        assert len(completed) == 94
        replay = replay_batch(config, completed)
        bfs, task = runner.install_upstream(lambda *a, **k: [])
        audited = aggregate(task, completed)
        requests = list(DATA.glob("puzzle_*/calls/*.request.json"))
        results = list(DATA.glob("puzzle_*/calls/*.result.json"))
        errors = [str(path) for path in results if read(path)["status"] == "error"]
        summary, _ = runner.summarize()
        report = {"source_manifest_verified": True, "completed_puzzles": len(completed),
                  "failed_puzzles": sorted(set(range(901, 1001)) - completed),
                  "request_files": len(requests), "result_records": len(results), "error_records": errors,
                  "runner_summary": summary, "replay": replay, "audit": audited}
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Report:", REPORT)
        print("Replay requests/choices/divergences:", replay["request_checks"], replay["choice_checks"], replay["trace_divergences"])
        print("Cache:", replay["cache_counts"], "Final prompts:", len(replay["final_prompt_calls"]))
        print("Audit:", audited["counts"])
    finally:
        socket.socket.connect = original_connect


if __name__ == "__main__":
    main()
