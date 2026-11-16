"""Run the pinned Princeton Game24 ToT BFS with recorded Azure calls.

The search, task, prompts and final evaluator are imported from third_party.
Only the legacy tot.models.gpt API boundary is replaced. No model call occurs
when this module is imported or when offline_check/prepare is called.
"""

import contextlib
import ast
import csv
import hashlib
import importlib
import io
import json
import sys
import time
import types
from collections import Counter
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
VENDOR = ROOT / "third_party/tree_of_thought_llm_8050e67"
RESULTS = ROOT / "results/game24/tot/upstream_reproduction_v5_omit_temperature_300_requests"
COMMIT = "8050e67d0e3a0fddc424d7fa5801538722a4c4cc"
ADAPTER_VERSION = "1.2.0"
MAX_API_REQUESTS_PER_PUZZLE = 300
TOKEN_CAP_NOTE = "Explicit token cap omitted; provider/model defaults apply. This differs from the upstream max_tokens=1000 setting."
UPSTREAM_FILES = (
    "LICENSE", "requirements.txt", "run.py", "scripts/game24/bfs.sh",
    "src/tot/__init__.py", "src/tot/methods/bfs.py", "src/tot/models.py",
    "src/tot/prompts/game24.py", "src/tot/tasks/__init__.py",
    "src/tot/tasks/base.py", "src/tot/tasks/game24.py", "src/tot/data/24/24.csv",
)


class ProtocolError(RuntimeError):
    pass


class RecordedFailure(RuntimeError):
    pass


class BudgetStop(RuntimeError):
    pass


class SystematicFailure(RuntimeError):
    pass


class ResponseDiagnosticFailure(RuntimeError):
    """A raw model reply was saved but cannot be safely passed to upstream parsing."""
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temp.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def install_upstream(gpt_boundary):
    """Load original task/BFS, substituting only legacy models.py's API boundary."""
    src = str(VENDOR / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    if "tot.models" not in sys.modules:
        shim = types.ModuleType("tot.models")
        shim.gpt = gpt_boundary
        sys.modules["tot.models"] = shim
    else:
        sys.modules["tot.models"].gpt = gpt_boundary
    bfs = importlib.import_module("tot.methods.bfs")
    task_module = importlib.import_module("tot.tasks.game24")
    bfs.gpt = gpt_boundary  # solve() makes an upstream partial around this.
    return bfs, task_module.Game24Task()


def settings(deployment, api_version, temperature_policy="explicit", n_policy="native", compatibility_decision=""):
    if temperature_policy not in ("explicit", "omit") or n_policy not in ("native", "split"):
        raise ValueError("Unsupported compatibility policy.")
    if (temperature_policy != "explicit" or n_policy != "native") and not compatibility_decision.strip():
        raise ValueError("Document an explicit compatibility decision before adapting upstream parameters.")
    return {"deployment": deployment, "api_version": api_version, "temperature": 0.7, "token_cap_note": TOKEN_CAP_NOTE, "max_api_requests_per_puzzle": MAX_API_REQUESTS_PER_PUZZLE, "temperature_policy": temperature_policy, "n_policy": n_policy, "compatibility_decision": compatibility_decision, "method_generate": "propose", "method_evaluate": "value", "method_select": "greedy", "n_generate_sample": 1, "n_evaluate_sample": 3, "n_select_sample": 5, "stages": 4}


def upstream_args(config):
    return SimpleNamespace(backend=config["deployment"], temperature=0.7, method_generate="propose", method_evaluate="value", method_select="greedy", n_generate_sample=1, n_evaluate_sample=3, n_select_sample=5, prompt_sample=None)


def manifest(config):
    declared = read_json(VENDOR / "PROVENANCE.json")
    hashes = {rel: sha((VENDOR / rel).read_bytes()) for rel in UPSTREAM_FILES}
    if hashes != declared["sha256"] or declared["commit"] != COMMIT:
        # Raw check unchanged; the extra labels only explain the failure.
        sys.path.insert(0, str(ROOT / "scripts"))
        from hash_compare import compare_file, describe
        details = "; ".join(f"{rel}: {describe(compare_file(VENDOR / rel, declared['sha256'].get(rel, '')))}"
                            for rel in UPSTREAM_FILES if hashes.get(rel) != declared["sha256"].get(rel))
        raise ProtocolError("Pinned upstream file hash mismatch. " + details)
    with (VENDOR / "src/tot/data/24/24.csv").open(encoding="utf-8-sig", newline="") as f:
        upstream = list(csv.DictReader(f))
    with (ROOT / "data/game24/24.csv").open(encoding="utf-8-sig", newline="") as f:
        project = list(csv.DictReader(f))
    ids = list(range(901, 1001))
    for index in range(900, 1000):
        assert upstream[index]["Puzzles"] == project[index]["Puzzles"]
        assert int(project[index]["Rank"]) == index + 1
    prompts = (VENDOR / "src/tot/prompts/game24.py").read_bytes()
    prompt_tree = ast.parse(prompts)
    prompt_hashes = {node.targets[0].id: sha(ast.literal_eval(node.value).encode("utf-8")) for node in prompt_tree.body if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id.endswith("prompt")}
    return {"repository": declared["repository"], "commit": COMMIT, "source_sha256": hashes, "upstream_dataset_sha256": hashes["src/tot/data/24/24.csv"], "project_dataset_sha256": sha((ROOT / "data/game24/24.csv").read_bytes()), "upstream_indices": list(range(900, 1000)), "project_ids": ids, "development_upstream_index": 0, "prompt_file_sha256": sha(prompts), "prompt_template_sha256": prompt_hashes, "settings": config, "token_cap_note": TOKEN_CAP_NOTE, "adapter_version": ADAPTER_VERSION, "api_boundary": "pinned tot.models.gpt substituted by recording Azure transport; search/task/prompts/evaluator unchanged", "paper": "https://arxiv.org/html/2305.10601"}


def prepare(config):
    expected = manifest(config)
    path = RESULTS / "manifest.json"
    if path.exists():
        if read_json(path) != expected:
            raise ProtocolError("Existing manifest differs; use a new result directory for a changed configuration.")
    else:
        atomic_json(path, expected)
    return expected


def azure_config():
    from dotenv import dotenv_values
    values = dotenv_values(ROOT / ".env")
    names = ("AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION")
    if any(not values.get(name) for name in names):
        raise ValueError("The existing .env is missing an Azure configuration field.")
    return values


def azure_client(values):
    from openai import AzureOpenAI
    return AzureOpenAI(api_key=values["AZURE_OPENAI_API_KEY"], azure_endpoint=values["AZURE_OPENAI_ENDPOINT"], api_version=values["AZURE_OPENAI_API_VERSION"], max_retries=0)


def api_kwargs(config, prompt, n, stop):
    kwargs = {"model": config["deployment"], "messages": [{"role": "user", "content": prompt}], "n": n, "stop": stop}
    if config["temperature_policy"] == "explicit":
        kwargs["temperature"] = config["temperature"]
    return kwargs


def response_diagnostics(samples, expected_count):
    """Describe raw-response problems without editing content or upstream parsing."""
    problems = []
    if len(samples) != expected_count:
        problems.append(f"sample_count:{len(samples)}/{expected_count}")
    for sample in samples:
        if not isinstance(sample.get("content"), str) or not sample["content"].strip():
            problems.append(f"empty_content:{sample['sample_index']}")
        if sample.get("finish_reason") == "length":
            problems.append(f"truncated:{sample['sample_index']}")
    return problems


def compatibility_check(config):
    """The only paid setup probe; records raw responses and parameter errors."""
    prepare(config)
    values = azure_config()
    if (values["AZURE_OPENAI_DEPLOYMENT"], values["AZURE_OPENAI_API_VERSION"]) != (config["deployment"], config["api_version"]):
        raise ProtocolError("Notebook configuration differs from .env.")
    client = azure_client(values)
    path = RESULTS / "compatibility.json"
    if path.exists():
        raise ProtocolError("Compatibility record exists. Review it before another paid probe.")
    probes = ([(f"three_samples_part_{i}", "Reply with one short word.", 1, None) for i in range(3)] if config["n_policy"] == "split" else [("three_samples", "Reply with one short word.", 3, None)])
    # The pinned propose/value BFS sends n=1 or n=3 and stop=None only.
    probes.append(("single_sample", "Reply with one short word.", 1, None))
    record = {"status": "running", "settings": config, "manifest_sha256": sha(canonical(manifest(config)).encode()), "probes": []}
    atomic_json(path, record)
    for name, prompt, n, stop in probes:
        kwargs = api_kwargs(config, prompt, n, stop)
        entry = {"name": name, "requested": {k: v for k, v in kwargs.items() if k != "messages"}, "messages": kwargs["messages"], "explicit_settings": sorted(kwargs), "omitted_settings": [key for key in ("max_tokens", "max_completion_tokens") if key not in kwargs], "started_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()}
        started = time.perf_counter()
        try:
            response = client.chat.completions.create(**kwargs)
            samples = [{"sample_index": getattr(choice, "index", i), "content": choice.message.content, "finish_reason": choice.finish_reason} for i, choice in enumerate(response.choices)]
            problems = response_diagnostics(samples, n)
            entry.update({"status": "ok" if not problems else "incompatible_response", "duration_seconds": time.perf_counter() - started, "raw_response": response.model_dump(mode="json"), "returned_model": response.model, "usage": response.usage.model_dump(mode="json") if response.usage else None, "finish_reasons": [c.finish_reason for c in response.choices], "diagnostics": problems})
        except Exception as error:
            entry.update({"status": "error", "duration_seconds": time.perf_counter() - started, "error_type": type(error).__name__, "error_message": str(error)})
        record["probes"].append(entry)
        atomic_json(path, record)
        if entry["status"] != "ok":
            record["status"] = "failed"
            atomic_json(path, record)
            return record
    record["status"] = "passed"
    atomic_json(path, record)
    return record


def require_compatibility(config):
    path = RESULTS / "compatibility.json"
    if not path.exists():
        raise ProtocolError("Run and review the live compatibility check first.")
    record = read_json(path)
    if record.get("status") != "passed" or record.get("settings") != config or record.get("manifest_sha256") != sha(canonical(manifest(config)).encode()):
        raise ProtocolError("Compatibility check did not pass for this exact manifest.")
    return record


def classify_error(error):
    message = str(error).lower()
    if getattr(error, "status_code", None) in (400, 401, 403, 404, 422):
        return "systematic"
    if type(error).__name__ in ("BadRequestError", "AuthenticationError", "PermissionDeniedError", "NotFoundError", "UnprocessableEntityError"):
        return "systematic"
    if any(term in message for term in ("authentication", "unauthorized", "invalid api key", "unsupported", "not supported", "unrecognized request", "badrequesterror", "temperature parameter", "token parameter")):
        return "systematic"
    return "isolated"


class RecordingTransport:
    def __init__(self, config, client=None):
        self.config = config
        self.client = client
        self.live_requests = 0
        self.puzzle_index = None
        self.cursor = 0

    def start(self, index):
        self.puzzle_index = index
        self.cursor = 0

    def __call__(self, prompt, model="gpt-4", temperature=0.7, max_tokens=1000, n=1, stop=None):
        if model != self.config["deployment"] or temperature != 0.7 or max_tokens != 1000:
            raise ProtocolError("Upstream model defaults/settings changed.")
        # Upstream gpt chunks n at 20. Game24 uses n=1 or n=3.
        if n > 20:
            return sum((self(prompt, model, temperature, max_tokens, min(n - i, 20), stop) for i in range(0, n, 20)), [])
        if self.config["n_policy"] == "split" and n > 1:
            return sum((self(prompt, model, temperature, max_tokens, 1, stop) for _ in range(n)), [])
        return self._one(prompt, n, stop)

    def _one(self, prompt, n, stop):
        index = self.puzzle_index
        if index is None:
            raise ProtocolError("Transport has no active puzzle.")
        self.cursor += 1
        folder = RESULTS / ("pilot" if index == 0 else f"puzzle_{index + 1:04d}") / "calls"
        stem = f"{self.cursor:06d}"
        request_path = folder / f"{stem}.request.json"
        result_path = folder / f"{stem}.result.json"
        kwargs = api_kwargs(self.config, prompt, n, stop)
        request = {"upstream_index": index, "call_index": self.cursor, "prompt": prompt, "model": self.config["deployment"], "api_version": self.config["api_version"], "temperature": 0.7, "legacy_max_tokens": 1000, "n": n, "stop": stop, "api_kwargs": kwargs, "sdk_arguments": sorted(kwargs), "omitted_settings": [key for key in ("temperature", "max_tokens", "max_completion_tokens") if key not in kwargs], "adapter_version": ADAPTER_VERSION}
        if request_path.exists():
            if read_json(request_path) != request:
                raise ProtocolError(f"Recorded request mismatch at {index}:{self.cursor}.")
            if not result_path.exists():
                raise RecordedFailure("A sent request has no saved response; manual reconciliation required.")
            saved = read_json(result_path)
            if saved["status"] != "ok":
                raise RecordedFailure(f"Saved {saved['error_type']} at {index}:{self.cursor}; no automatic retry.")
            if saved.get("diagnostics"):
                raise ResponseDiagnosticFailure(f"Saved response diagnostics at {index}:{self.cursor}: {saved['diagnostics']}")
            return [sample["content"] for sample in saved["samples"]]
        if self.client is None:
            raise ProtocolError(f"No recorded response at {index}:{self.cursor}; live calls disabled.")
        prior_attempts = len(list(folder.glob("*.request.json")))
        if prior_attempts >= self.config["max_api_requests_per_puzzle"]:
            raise BudgetStop(f"BUDGET_EXHAUSTED: {prior_attempts}/{self.config['max_api_requests_per_puzzle']} outbound attempts for puzzle {index + 1}.")
        atomic_json(request_path, request)
        started = time.perf_counter()
        self.live_requests += 1
        try:
            response = self.client.chat.completions.create(**request["api_kwargs"])
            samples = [{"sample_index": getattr(choice, "index", i), "content": choice.message.content, "finish_reason": choice.finish_reason} for i, choice in enumerate(response.choices)]
            diagnostics = response_diagnostics(samples, n)
            saved = {"status": "ok", "duration_seconds": time.perf_counter() - started, "raw_response": response.model_dump(mode="json"), "returned_model": response.model, "usage": response.usage.model_dump(mode="json") if response.usage else None, "samples": samples, "diagnostics": diagnostics}
            atomic_json(result_path, saved)
            if diagnostics:
                raise ResponseDiagnosticFailure(f"Azure response diagnostics at {index}:{self.cursor}: {diagnostics}; raw response saved.")
            return [sample["content"] for sample in samples]
        except Exception as error:
            if not result_path.exists():
                atomic_json(result_path, {"status": "error", "duration_seconds": time.perf_counter() - started, "error_type": type(error).__name__, "error_message": str(error), "classification": classify_error(error)})
            raise


def puzzle_folder(index):
    return RESULTS / ("pilot" if index == 0 else f"puzzle_{index + 1:04d}")


def secondary_exact_audit(output, numbers):
    """Independent post-search audit; does not affect selection or upstream score."""
    expression = output.strip().split("\n")[-1].lower().removeprefix("answer: ").split("=")[0].strip()
    used = []

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            used.append(node.value)
            return Fraction(node.value)
        if isinstance(node, ast.BinOp):
            a, b = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Add): return a + b
            if isinstance(node.op, ast.Sub): return a - b
            if isinstance(node.op, ast.Mult): return a * b
            if isinstance(node.op, ast.Div): return a / b
        raise ValueError("Unsupported expression")

    try:
        value = evaluate(ast.parse(expression, mode="eval").body)
        return Counter(used) == Counter(numbers) and value == 24
    except (SyntaxError, ValueError, ZeroDivisionError, TypeError):
        return False


def run_indices(config, indices, live=True):
    prepare(config)
    require_compatibility(config)
    values = azure_config()
    if (values["AZURE_OPENAI_DEPLOYMENT"], values["AZURE_OPENAI_API_VERSION"]) != (config["deployment"], config["api_version"]):
        raise ProtocolError("Notebook configuration differs from .env.")
    transport = RecordingTransport(config, azure_client(values) if live else None)
    bfs, task = install_upstream(transport)
    args = upstream_args(config)
    for index in indices:
        transport.start(index)
        folder = puzzle_folder(index)
        path = folder / "result.json"
        existing = read_json(path) if path.exists() else None
        started = time.perf_counter()
        try:
            bfs.gpt = transport  # reset upstream's global partial between puzzles
            with contextlib.redirect_stdout(io.StringIO()):
                ys, info = bfs.solve(args, task, index, to_print=False)
            if existing is not None and existing.get("status") == "complete":
                if ys != existing["ys"] or info != existing["search_info"]:
                    raise ProtocolError(f"Replay diverged for upstream index {index}.")
                print(f"ID {index + 1}: replayed completed puzzle; no API requests", flush=True)
                continue
            upstream_infos = [task.test_output(index, y) for y in ys]
            scores = [item["r"] for item in upstream_infos]
            numbers = list(map(int, task.get_input(index).split()))
            secondary = [secondary_exact_audit(y, numbers) for y in ys]
            result = {"status": "complete", "upstream_index": index, "project_id": index + 1, "input": task.get_input(index), "ys": ys, "search_info": info, "upstream_infos": upstream_infos, "upstream_avg": sum(scores) / len(scores), "upstream_any": bool(any(scores)), "secondary_exact_valid": secondary, "secondary_avg": sum(secondary) / len(secondary), "secondary_any": bool(any(secondary)), "request_count": transport.cursor, "elapsed_seconds": time.perf_counter() - started}
            atomic_json(path, result)
            print(f"ID {index + 1}: complete; upstream any={int(result['upstream_any'])}; calls={transport.cursor}", flush=True)
        except BudgetStop as error:
            atomic_json(folder / "state.json", {"status": "incomplete", "reason": "BUDGET_EXHAUSTED", "message": str(error), "request_count": len(list((folder / "calls").glob("*.request.json")))})
            print(f"ID {index + 1}: incomplete (BUDGET_EXHAUSTED); next puzzle", flush=True)
            continue
        except KeyboardInterrupt:
            atomic_json(folder / "state.json", {"status": "incomplete", "reason": "interrupted", "request_count": transport.cursor})
            print(f"ID {index + 1}: incomplete (interrupted)", flush=True)
            raise
        except ProtocolError:
            raise
        except Exception as error:
            category = classify_error(error)
            reason = "response_diagnostic" if isinstance(error, ResponseDiagnosticFailure) else category
            atomic_json(folder / "state.json", {"status": "incomplete", "reason": reason, "error_type": type(error).__name__, "message": str(error), "request_count": transport.cursor})
            print(f"ID {index + 1}: incomplete ({type(error).__name__}); calls={transport.cursor}", flush=True)
            if category == "systematic":
                raise SystematicFailure("Systematic API or parameter failure; batch stopped.") from error
    return summarize(indices)


def mark_pilot_reviewed(note):
    result_path = puzzle_folder(0) / "result.json"
    if not result_path.exists() or read_json(result_path).get("status") != "complete":
        raise ProtocolError("Pilot must complete before review.")
    if not note.strip():
        raise ValueError("Write a brief human review note.")
    atomic_json(RESULTS / "pilot_review.json", {"pilot_result_sha256": sha(result_path.read_bytes()), "review_note": note})


def require_pilot_review():
    review = RESULTS / "pilot_review.json"
    result = puzzle_folder(0) / "result.json"
    if not review.exists() or not result.exists() or read_json(review).get("pilot_result_sha256") != sha(result.read_bytes()):
        # Raw check unchanged; the extra labels only explain the failure.
        details = ""
        if review.exists() and result.exists():
            sys.path.insert(0, str(ROOT / "scripts"))
            from hash_compare import compare_file, describe
            details = " pilot result.json: " + describe(compare_file(result, read_json(review).get("pilot_result_sha256", "")))
        raise ProtocolError("Review the completed pilot and record approval before the batch." + details)


def run_pilot(config):
    return run_indices(config, [0])


def run_batch(config):
    require_pilot_review()
    return run_indices(config, list(range(900, 1000)))


def summarize(indices=range(900, 1000)):
    rows = []
    calls = []
    request_files = []
    for index in indices:
        folder = puzzle_folder(index)
        result = folder / "result.json"
        state = folder / "state.json"
        if result.exists() and read_json(result).get("status") == "complete":
            rec = read_json(result)
            rows.append({"project_id": index + 1, "status": "complete", "upstream_avg": rec["upstream_avg"], "upstream_any": int(rec["upstream_any"]), "secondary_avg": rec["secondary_avg"], "secondary_any": int(rec["secondary_any"]), "failure": ""})
        else:
            reason = read_json(state).get("reason", "not_started") if state.exists() else "not_started"
            rows.append({"project_id": index + 1, "status": "incomplete", "upstream_avg": "", "upstream_any": "", "secondary_avg": "", "secondary_any": "", "failure": reason})
        calls.extend(folder.glob("calls/*.result.json"))
        request_files.extend(folder.glob("calls/*.request.json"))
    successful = [read_json(path) for path in calls if read_json(path).get("status") == "ok"]
    failed = [read_json(path) for path in calls if read_json(path).get("status") != "ok"]
    completed = [r for r in rows if r["status"] == "complete"]
    summary = {"planned": len(rows), "completed": len(completed), "incomplete": len(rows) - len(completed), "upstream_average_over_completed": sum(float(r["upstream_avg"]) for r in completed) / len(completed) if completed else None, "upstream_any_over_completed": sum(int(r["upstream_any"]) for r in completed) / len(completed) if completed else None, "upstream_average_over_planned": sum(float(r["upstream_avg"] or 0) for r in rows) / len(rows), "upstream_any_over_planned": sum(int(r["upstream_any"] or 0) for r in rows) / len(rows), "secondary_average_over_planned": sum(float(r["secondary_avg"] or 0) for r in rows) / len(rows), "secondary_any_over_planned": sum(int(r["secondary_any"] or 0) for r in rows) / len(rows), "requests_sent": len(request_files), "responses_recorded": len(calls), "ambiguous_requests": len(request_files) - len(calls), "completions_received": sum(len(r["samples"]) for r in successful), "failed_requests": len(failed), "prompt_tokens": sum((r.get("usage") or {}).get("prompt_tokens", 0) for r in successful), "completion_tokens": sum((r.get("usage") or {}).get("completion_tokens", 0) for r in successful), "request_seconds": sum(r.get("duration_seconds", 0) for r in successful + failed), "failure_reasons": sorted({r["failure"] for r in rows if r["failure"]})}
    summary["response_diagnostic_calls"] = sum(bool(r.get("diagnostics")) for r in successful)
    return summary, rows


def save_summary():
    summary, rows = summarize()
    atomic_json(RESULTS / "summary.json", summary)
    with (RESULTS / "per_puzzle_summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return summary
