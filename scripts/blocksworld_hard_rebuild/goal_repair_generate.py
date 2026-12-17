"""Goal-test repair for hard BlocksWorld attempts 1 and 5, step 2: model feedback on the goal test (PAID, <= 10 calls).

This is the only file of the rebuild folder that can reach the model. It is an adapted run (extension): the original
generation loop (notebook 04, cell 40) unit-tests the successor and the heuristic but never the goal test.

    python -m scripts.blocksworld_hard_rebuild.goal_repair_generate --dry-run   # print the first request, no call
    python -m scripts.blocksworld_hard_rebuild.goal_repair_generate             # the paid feedback rounds

Rules kept here:
- Same Azure deployment as the original runs, read from .env exactly as notebook 04 does (cell 22 code, copied).
  The deployment name must equal the saved one (gpt-6-luna-2, notebook cell 62 output) and every answer must come
  from the saved model (gpt-6-luna-2026-09-22, cell 65 output); otherwise the run stops.
- Settings: cell 20 LLM_SETTINGS + METHOD_LLM["tos"] through cell 22 _request (so nothing but model, messages and
  max_completion_tokens=16384 is sent). One request per call: no automatic retries (max_retries=0, no retry loop).
- A hard cap of 10 requests in total, counted from the append-only calls_log.jsonl before every request.
- Every request and response is written to calls_log.jsonl before anything else happens.
- Only the goal test changes. The successor and heuristic are byte copies of the recovered code.
- Model-written code is never run in this process: the goal tests run in a subprocess with the network blocked.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import perf_counter

from . import nbcode as nb      # tos_extract_python (cell 40); nbcode has no client code

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/blocksworld_hard_goal_repair_v1"
RECOVERED = ROOT / "results/_derived/blocksworld_hard/recovered_tos_ours"
CALLS_LOG = OUT / "calls_log.jsonl"
MAX_CALLS = 10
MAX_ROUNDS = 2
ATTEMPTS = (1, 5)
EXPECTED_DEPLOYMENT = "gpt-6-luna-2"          # notebook 04 cell 62 output: "Deployment / model | gpt-6-luna-2"
EXPECTED_MODEL = "gpt-6-luna-2026-09-22"      # notebook 04 cell 65 output (model name returned by the deployment)
EFFORT_SUPPORTED = True                       # notebook 04 cell 65 output: "EFFORT_SUPPORTED = True"

# ==== notebook 04 cell 20 (verbatim) ====
LLM_SETTINGS = {"max_completion_tokens": 16384, "timeout": 300, "retries": 4,
                "temperature": None, "top_p": None, "seed": None, "reasoning_effort": None}

METHOD_LLM = {
    "cot":        {"max_completion_tokens": 32768, "reasoning_effort": None},   # long reasoning for up to 20 blocks
    "tos":        {"max_completion_tokens": 16384, "reasoning_effort": None},   # code generation (same as 502 run)
    "rap_policy": {"max_completion_tokens": 4096,  "reasoning_effort": "low"},  # short JSON ratings, many calls
    "rap_world":  {"max_completion_tokens": 4096,  "reasoning_effort": "low"},  # short ADD/DEL answers, many calls
}

# ==== notebook 04 cell 22 (verbatim) ====
_DECODING_KEYS = ("temperature", "top_p", "seed", "reasoning_effort")

llm_client, config = None, {}

def read_env(path):
    values = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1); values[k.strip()] = v.strip().strip('"').strip("'")
    return values

def get_client():
    """Create the Azure client on first use (needs .env with the four AZURE_OPENAI_* values)."""
    global llm_client, config
    if llm_client is None:
        from openai import AzureOpenAI                       # pip install openai (only needed for paid runs)
        env = ROOT / ".env"
        if not env.is_file(): raise FileNotFoundError(f"No .env file at {env}")
        config = read_env(env)
        miss = [k for k in ("AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT",
                            "AZURE_OPENAI_API_VERSION") if not config.get(k)]
        if miss: raise RuntimeError(f"Missing or empty in .env: {miss}")
        llm_client = AzureOpenAI(api_key=config["AZURE_OPENAI_API_KEY"], azure_endpoint=config["AZURE_OPENAI_ENDPOINT"],
                                 api_version=config["AZURE_OPENAI_API_VERSION"], max_retries=0)
    return llm_client

def _request(messages, sample, overrides):
    s = {**LLM_SETTINGS, **(overrides or {})}
    if EFFORT_SUPPORTED is False:
        s["reasoning_effort"] = None
    extra = {k: s[k] for k in _DECODING_KEYS if s.get(k) is not None}
    return {"deployment": config.get("AZURE_OPENAI_DEPLOYMENT"), "messages": messages,
            "max_completion_tokens": s["max_completion_tokens"], "sample": sample, **extra}, extra

# ==== notebook 04 cell 40 (verbatim) ====
TOS_SUCC_PROMPT = (
    "I am playing with a set of blocks where I need to arrange the blocks into stacks. Here are the actions I can do\n"
    "Pick up a block\nUnstack a block from on top of another block\nPut down a block\nStack a block on top of another block\n"
    "I have the following restrictions on my actions:\n"
    "I can only pick up or unstack one block at a time.\nI can only pick up or unstack a block if my hand is empty.\n"
    "I can only pick up a block if the block is on the table and the block is clear. A block is clear if the block has no other "
    "blocks on top of it and if the block is not picked up.\n"
    "I can only unstack a block from on top of another block if the block I am unstacking was really on top of the other block.\n"
    "I can only unstack a block from on top of another block if the block I am unstacking is clear.\n"
    "Once I pick up or unstack a block, I am holding the block.\nI can only put down a block that I am holding.\n"
    "I can only stack a block on top of another block if I am holding the block being stacked.\n"
    "I can only stack a block on top of another block if the block onto which I am stacking the block is clear.\n"
    "Once I put down or stack a block, my hand becomes empty.\n"
    'If a state is defined by a list of following predicates "clear block", "on-table block", "arm-empty", "holding block", '
    'and "on block1 block2", how are successor states defined? Provide only the python code that returns a list of successor '
    "states for a state.\n"
    'Represent a state as a Python set of strings, for example {"clear a", "on-table a", "on b a", "arm-empty"}, '
    "and return each successor as a new set of strings.")

TOS_GOAL_PROMPT = ("Provide only the python code that tests whether a state is a goal state. "
                   "Assume that the goal configuration is provided in the same format. "
                   "The function must be called is_goal_state(state, goal_state).")


# ==== glue (not from the notebook) ====
FORMAT_SENTENCE = TOS_SUCC_PROMPT[TOS_SUCC_PROMPT.index("Represent a state as"):TOS_SUCC_PROMPT.index(", and return each successor")] + "."
GOAL_REQUEST = FORMAT_SENTENCE + " " + TOS_GOAL_PROMPT
FEEDBACK_END = " Please rewrite the goal test function. Provide only the python code."


class BudgetExceeded(RuntimeError):
    pass


class StopRun(RuntimeError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log(entry):
    OUT.mkdir(parents=True, exist_ok=True)
    with CALLS_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def logged():
    if not CALLS_LOG.exists():
        return []
    return [json.loads(l) for l in CALLS_LOG.read_text(encoding="utf-8").splitlines() if l.strip()]


def requests_sent():
    return sum(e["event"] == "request" for e in logged())


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def recovered(attempt):
    folder = RECOVERED / f"attempt_{attempt:02d}"
    files = json.loads((RECOVERED / "manifest.json").read_text(encoding="utf-8"))["attempts"][f"attempt_{attempt:02d}"]["files"]
    out = {}
    for part in ("successor", "goal", "heuristic"):
        text = (folder / f"{part}.py").read_text(encoding="utf-8")
        if sha(text) != files[f"{part}.py"]["sha256"]:
            raise StopRun(f"Recovered {part}.py of attempt {attempt} does not match its manifest")
        out[part] = text
    return out


def goal_tests(goal_code):
    """Run goal_tests.py on model-written code in a separate process with the network blocked."""
    proc = subprocess.run([sys.executable, "-m", "scripts.blocksworld_hard_rebuild.goal_tests", "--stdin"], cwd=ROOT,
                          env={**os.environ, "PYTHONHASHSEED": "0"}, input=goal_code.encode("utf-8"),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
    if proc.returncode != 0:
        return {"ok": False, "first_failure": f"the goal tests could not run: {proc.stderr.decode(errors='replace')[-500:]}",
                "groups": {}, "runner_error": True}
    return json.loads(proc.stdout)


def check_settings():
    global config
    config = read_env(ROOT / ".env")
    if config.get("AZURE_OPENAI_DEPLOYMENT") != EXPECTED_DEPLOYMENT:
        raise StopRun(f".env deployment is {config.get('AZURE_OPENAI_DEPLOYMENT')!r}, not the saved {EXPECTED_DEPLOYMENT!r}")


def paid_call(messages, attempt, round_no):
    """One request, counted against MAX_CALLS before it is sent. Returns the response record."""
    n = requests_sent()
    if n >= MAX_CALLS:
        raise BudgetExceeded(f"{n} requests already sent; the limit is {MAX_CALLS}. Nothing was sent.")
    request, extra = _request(messages, attempt, METHOD_LLM["tos"])                # cell 22
    log({"event": "request", "call": n + 1, "attempt": attempt, "round": round_no, "time_utc": now(),
         "api_version": config.get("AZURE_OPENAI_API_VERSION"), "request": request,
         "sent_parameters": {"model": request["deployment"], "max_completion_tokens": request["max_completion_tokens"], **extra}})
    t0 = datetime.now(timezone.utc)
    s0 = perf_counter()
    try:
        # the same call as llm_chat (cell 22), with the same client and options
        r = get_client().with_options(timeout=LLM_SETTINGS["timeout"], max_retries=0).chat.completions.create(
            model=request["deployment"], messages=messages, max_completion_tokens=request["max_completion_tokens"], **extra)
    except Exception as e:
        log({"event": "error", "call": n + 1, "attempt": attempt, "round": round_no, "time_utc": now(),
             "error": f"{type(e).__name__} {getattr(e, 'status_code', '')}".strip(), "message": str(e)[:2000],
             "seconds": perf_counter() - s0})
        raise StopRun(f"Request {n + 1} failed ({type(e).__name__}); not retried. See {CALLS_LOG}") from e
    c = r.choices[0]
    rec = {"event": "response", "call": n + 1, "attempt": attempt, "round": round_no, "time_utc": now(),
           "started_utc": t0.isoformat(timespec="seconds"), "seconds": perf_counter() - s0, "id": getattr(r, "id", None),
           "model": r.model, "finish_reason": c.finish_reason, "text": c.message.content or "",
           "usage": r.usage.model_dump(mode="json") if r.usage else None}
    log(rec)
    if r.model != EXPECTED_MODEL:
        raise StopRun(f"Answer came from {r.model!r}, not {EXPECTED_MODEL!r}; stopped after logging it")
    return rec


USAGE_FIELDS = ["call", "attempt", "round", "model", "finish_reason", "input_tokens", "output_tokens", "reasoning_tokens",
                "request_seconds"]


def usage_row(rec):
    u = rec.get("usage") or {}
    return {"call": rec["call"], "attempt": rec["attempt"], "round": rec["round"], "model": rec["model"],
            "finish_reason": rec["finish_reason"], "input_tokens": u.get("prompt_tokens") or 0,
            "output_tokens": u.get("completion_tokens") or 0,
            "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0,
            "request_seconds": round(rec["seconds"], 3)}


def first_messages(goal_code):
    return [{"role": "user", "content": GOAL_REQUEST},
            {"role": "assistant", "content": "```python\n" + goal_code.strip() + "\n```"}]


def repair(attempt, dry_run=False):
    folder = OUT / f"attempt_{attempt:02d}"
    if (folder / "result.json").exists():
        print(f"attempt {attempt}: already done ({folder / 'result.json'}); nothing sent")
        return json.loads((folder / "result.json").read_text(encoding="utf-8"))
    if any(e.get("attempt") == attempt for e in logged()):
        raise StopRun(f"calls_log.jsonl already has requests for attempt {attempt} but no result.json: check it by hand")
    code = recovered(attempt)
    goal_code = code["goal"]
    test = goal_tests(goal_code)
    history = [{"round": 0, "source": "recovered", "goal_code": goal_code, "ok": test["ok"], "first_failure": test.get("first_failure"),
                "groups": test.get("groups")}]
    msgs = first_messages(goal_code)
    calls = []
    rounds = 0
    while not test["ok"] and rounds < MAX_ROUNDS:
        rounds += 1
        msgs.append({"role": "user", "content": "FEEDBACK: " + test["first_failure"] + FEEDBACK_END})
        if dry_run:
            print(json.dumps(msgs, indent=1))
            return None
        rec = paid_call(msgs, attempt, rounds)
        calls.append(rec)
        msgs.append({"role": "assistant", "content": rec["text"]})
        goal_code = nb.tos_extract_python(rec["text"])                                 # cell 40
        test = goal_tests(goal_code)
        history.append({"round": rounds, "source": f"call {rec['call']}", "goal_code": goal_code, "ok": test["ok"],
                        "first_failure": test.get("first_failure"), "groups": test.get("groups")})
        print(f"attempt {attempt} round {rounds}: goal tests {'pass' if test['ok'] else 'FAIL'}")
    folder.mkdir(parents=True, exist_ok=True)
    for part in ("successor", "heuristic"):                                           # unchanged (byte copies)
        shutil.copyfile(RECOVERED / f"attempt_{attempt:02d}" / f"{part}.py", folder / f"{part}.py")
    (folder / "goal.py").write_bytes(goal_code.encode("utf-8"))                       # the repaired goal test (LF, as recovered)
    (folder / "conversation.json").write_text(json.dumps({
        "attempt": attempt, "messages": msgs, "test_history": history,
        "note": ("Message 1 = the state-format sentence of cell 40's TOS_SUCC_PROMPT (up to the example) + cell 40's "
                 "TOS_GOAL_PROMPT. Message 2 = the attempt's recovered goal code (the original answer text was not saved, "
                 "only the code printed in cell 68). Then one FEEDBACK message per round, in the notebook's feedback style.")},
        indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    rows = [usage_row(r) for r in calls]
    with (folder / "usage.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=USAGE_FIELDS)
        w.writeheader()
        w.writerows(rows)
    result = {"attempt": attempt, "rounds": rounds, "calls": len(calls), "goal_tests_pass": test["ok"],
              "input_tokens": sum(r["input_tokens"] for r in rows), "output_tokens": sum(r["output_tokens"] for r in rows),
              "reasoning_tokens": sum(r["reasoning_tokens"] for r in rows),
              "request_seconds": round(sum(r["request_seconds"] for r in rows), 3),
              "sha256": {p: sha((folder / f"{p}.py").read_text(encoding="utf-8")) for p in ("successor", "goal", "heuristic")},
              "unchanged_from_recovered": {p: sha(code[p]) == sha((folder / f"{p}.py").read_text(encoding="utf-8"))
                                           for p in ("successor", "heuristic")}}
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return result


def main(argv):
    dry = argv == ["--dry-run"]
    if argv and not dry:
        raise SystemExit("Use: goal_repair_generate [--dry-run]")
    check_settings()
    print(f"Deployment {config['AZURE_OPENAI_DEPLOYMENT']} (API {config.get('AZURE_OPENAI_API_VERSION')}); "
          f"requests already sent: {requests_sent()} of {MAX_CALLS}")
    for k in ATTEMPTS:
        r = repair(k, dry_run=dry)
        if r:
            print(f"attempt {k}: rounds {r['rounds']}, calls {r['calls']}, goal tests {'pass' if r['goal_tests_pass'] else 'FAIL'}, "
                  f"tokens in/out/reasoning {r['input_tokens']}/{r['output_tokens']}/{r['reasoning_tokens']}")
    print(f"Requests sent in total: {requests_sent()} of {MAX_CALLS}")


if __name__ == "__main__":
    main(sys.argv[1:])
