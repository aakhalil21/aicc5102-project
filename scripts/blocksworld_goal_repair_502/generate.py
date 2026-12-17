"""502-set goal-test repair for fresh ToS attempt 2, step 3: model feedback on the goal test (PAID, at most 2 calls).

This is the only file in scripts/blocksworld_goal_repair_502/ that can reach the model.

    python -m scripts.blocksworld_goal_repair_502.generate --dry-run   # check the saved conversation, print the request
    python -m scripts.blocksworld_goal_repair_502.generate             # the paid feedback round(s)

Rules kept here:
- .env is read exactly as notebook 03 does (cell 26 code, copied). The deployment must be the one attempt 2 used:
  gpt-6-luna-2 (proved by recomputing attempt 2's saved cache keys in fresh_tos_calls/). Every answer must come from
  gpt-6-luna-2026-09-22 (the model in tos_fresh_codegen_costs.csv); otherwise the run stops.
- The request is built like cell 29's llm_chat: model, messages and max_completion_tokens=16384, timeout 240 s,
  max_retries=0. No retry loop (cell 26 LLM_SETTINGS has retries 0).
- At most 2 requests in total, counted from the append-only calls_log.jsonl before every request.
- The log never holds the API key, the endpoint URL or any header. Error messages are scrubbed of both values.
- The saved conversation of attempt 2 is continued unchanged. It is checked first: user/assistant turns, the last
  turn is the model's goal answer, and its code equals the saved goal_final.py; the first answer equals successor_final.py.
- Model-written code is not run in this process: the goal tests run in worker.py with the network blocked.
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

from . import nbcode03 as nb      # tos_extract_python (cell 52); nbcode03 has no client code

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/blocksworld_goal_repair_502_v1"
SAVED = ROOT / "results/blocksworld/fresh_tos/attempt_02"
CALLS_LOG = OUT / "calls_log.jsonl"
MAX_CALLS = 2
MAX_ROUNDS = 2
ATTEMPT = 2
EXPECTED_DEPLOYMENT = "gpt-6-luna-2"
EXPECTED_MODEL = "gpt-6-luna-2026-09-22"
config, llm_client = {}, None


# ==== notebook 03 cell 26 (verbatim) ====
def read_env(path):
    """Read KEY=VALUE lines from .env (works with or without python-dotenv)."""
    try:
        from dotenv import dotenv_values
        return dict(dotenv_values(path))
    except ModuleNotFoundError:
        values = {}
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip().strip('"').strip("'")
        return values

ENV_FILE = ROOT / ".env"

LLM_SETTINGS = {"max_completion_tokens": 16384, "timeout": 240, "retries": 0}


# ==== notebook 03 cell 29 (verbatim) ====
for _k in ("temperature", "top_p", "seed", "reasoning_effort"):
    LLM_SETTINGS.setdefault(_k, None)
_DECODING_KEYS = ("temperature", "top_p", "seed", "reasoning_effort")


# ==== glue ====
def connect():
    """Cell 26's client code, run only for the paid call. Its statements are copied verbatim (tested)."""
    global config, required, missing, llm_client
    try:
        from openai import AzureOpenAI
    except ModuleNotFoundError as e:
        raise ModuleNotFoundError(
            f"{e}. The notebook is not running on the project .venv. "
            "Select the .venv kernel (top right), then restart the kernel.") from None
    if not ENV_FILE.is_file():
        raise FileNotFoundError(f"No .env file at {ENV_FILE}. Create it in the project folder (next to data/).")
    config = read_env(ENV_FILE)
    required = ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT",
                "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION"]
    missing = [k for k in required if not config.get(k)]
    if missing:
        raise RuntimeError(f"Missing or empty in .env: {missing}")
    llm_client = AzureOpenAI(api_key=config["AZURE_OPENAI_API_KEY"],
                             azure_endpoint=config["AZURE_OPENAI_ENDPOINT"],
                             api_version=config["AZURE_OPENAI_API_VERSION"],
                             max_retries=0)
    return llm_client


# ==== glue ====
FEEDBACK_END = " Please rewrite the goal test function. Provide only the python code."
USAGE_FIELDS = ["call", "round", "model", "finish_reason", "input_tokens", "output_tokens", "reasoning_tokens", "request_seconds"]


class BudgetExceeded(RuntimeError):
    pass


class StopRun(RuntimeError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scrub(text):
    """Remove the key and the endpoint from any text before it is logged."""
    for k in ("AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"):
        v = config.get(k)
        if v:
            text = text.replace(v, f"<{k} removed>").replace(v.rstrip("/"), f"<{k} removed>")
    return text


def log(entry):
    OUT.mkdir(parents=True, exist_ok=True)
    with CALLS_LOG.open("a", encoding="utf-8", newline="\n") as f:
        f.write(scrub(json.dumps(entry, ensure_ascii=False)) + "\n")
        f.flush()
        os.fsync(f.fileno())


def logged():
    if not CALLS_LOG.exists():
        return []
    return [json.loads(l) for l in CALLS_LOG.read_text(encoding="utf-8").splitlines() if l.strip()]


def requests_sent():
    return sum(e["event"] == "request" for e in logged())


def saved_conversation():
    """Attempt 2's saved conversation, checked so that it can be continued unchanged."""
    conv = json.loads((SAVED / "conversation.json").read_text(encoding="utf-8"))
    msgs = conv["messages"]
    roles = [m["role"] for m in msgs]
    if roles != ["user", "assistant"] * (len(msgs) // 2) or len(msgs) != 4:
        raise StopRun(f"unexpected turns in the saved conversation: {roles}")
    if msgs[0]["content"] != nb.TOS_SUCC_PROMPT or msgs[2]["content"] != nb.TOS_GOAL_PROMPT:
        raise StopRun("the saved prompts are not notebook 03's TOS_SUCC_PROMPT / TOS_GOAL_PROMPT")
    succ = (SAVED / "successor_final.py").read_text(encoding="utf-8")
    goal = (SAVED / "goal_final.py").read_text(encoding="utf-8")
    if nb.tos_extract_python(msgs[1]["content"]) != succ or nb.tos_extract_python(msgs[3]["content"]) != goal:
        raise StopRun("the saved answers do not match successor_final.py / goal_final.py")
    return conv, succ, goal


def goal_tests(goal_code):
    proc = subprocess.run([sys.executable, "-m", "scripts.blocksworld_goal_repair_502.worker"], cwd=ROOT,
                          env={**os.environ, "PYTHONHASHSEED": "0"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          input=json.dumps({"mode": "goal_tests", "goal_code": goal_code}).encode(), timeout=600)
    out = json.loads(proc.stdout)
    if not out.get("ok"):
        return {"ok": False, "first_failure": f"the goal tests could not run: {out.get('error_message')}", "groups": {}}
    return out["result"]


def check_settings():
    global config
    config = read_env(ENV_FILE)                                                    # cell 26
    if config.get("AZURE_OPENAI_DEPLOYMENT") != EXPECTED_DEPLOYMENT:
        raise StopRun(f".env deployment is {config.get('AZURE_OPENAI_DEPLOYMENT')!r}, not {EXPECTED_DEPLOYMENT!r}")


def paid_call(messages, round_no):
    n = requests_sent()
    if n >= MAX_CALLS:
        raise BudgetExceeded(f"{n} requests already sent; the limit is {MAX_CALLS}. Nothing was sent.")
    # the request of cell 29's llm_chat (sample = attempt, as tos_generate uses; it is only part of the cache key)
    extra = {k: LLM_SETTINGS[k] for k in _DECODING_KEYS if LLM_SETTINGS.get(k) is not None}
    request = {"deployment": config["AZURE_OPENAI_DEPLOYMENT"], "messages": messages,
               "max_completion_tokens": LLM_SETTINGS["max_completion_tokens"], "sample": ATTEMPT, **extra}
    log({"event": "request", "call": n + 1, "attempt": ATTEMPT, "round": round_no, "time_utc": now(),
         "api_version": config.get("AZURE_OPENAI_API_VERSION"), "request": request,
         "sent_parameters": {"model": request["deployment"], "max_completion_tokens": request["max_completion_tokens"], **extra},
         "timeout_seconds": LLM_SETTINGS["timeout"], "max_retries": 0})
    client = llm_client or connect()
    t0 = perf_counter()
    try:
        r = client.with_options(timeout=LLM_SETTINGS["timeout"], max_retries=0) \
            .chat.completions.create(model=request["deployment"], messages=messages,
                                     max_completion_tokens=request["max_completion_tokens"], **extra)
    except Exception as e:
        log({"event": "error", "call": n + 1, "round": round_no, "time_utc": now(), "error": type(e).__name__,
             "status_code": getattr(e, "status_code", None), "message": str(e)[:2000], "seconds": perf_counter() - t0})
        raise StopRun(f"request {n + 1} failed ({type(e).__name__}); not retried; see {CALLS_LOG}") from None
    c = r.choices[0]
    rec = {"event": "response", "call": n + 1, "attempt": ATTEMPT, "round": round_no, "time_utc": now(),
           "seconds": perf_counter() - t0, "id": getattr(r, "id", None), "model": r.model,
           "finish_reason": c.finish_reason, "text": c.message.content or "",
           "usage": r.usage.model_dump(mode="json") if r.usage else None}
    log(rec)
    if r.model != EXPECTED_MODEL:
        raise StopRun(f"the answer came from {r.model!r}, not {EXPECTED_MODEL!r}; stopped after logging it")
    return rec


def usage_row(rec):
    u = rec.get("usage") or {}
    return {"call": rec["call"], "round": rec["round"], "model": rec["model"], "finish_reason": rec["finish_reason"],
            "input_tokens": u.get("prompt_tokens") or 0, "output_tokens": u.get("completion_tokens") or 0,
            "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0,
            "request_seconds": round(rec["seconds"], 3)}


def repair(dry_run=False):
    folder = OUT / f"attempt_{ATTEMPT:02d}"
    if (folder / "result.json").exists():
        print(f"attempt {ATTEMPT}: already done ({folder / 'result.json'}); nothing sent")
        return json.loads((folder / "result.json").read_text(encoding="utf-8"))
    if logged():
        raise StopRun("calls_log.jsonl already has entries but there is no result.json: check it by hand")
    conv, succ, goal_code = saved_conversation()
    msgs = [dict(m) for m in conv["messages"]]
    test = goal_tests(goal_code)
    history = [{"round": 0, "source": "saved goal_final.py", "goal_code": goal_code, "ok": test["ok"],
                "first_failure": test.get("first_failure"), "groups": test.get("groups")}]
    calls, rounds = [], 0
    while not test["ok"] and rounds < MAX_ROUNDS:
        rounds += 1
        msgs.append({"role": "user", "content": "FEEDBACK: " + test["first_failure"] + FEEDBACK_END})
        if dry_run:
            print(f"saved conversation OK ({len(conv['messages'])} messages); the new message would be:")
            print(json.dumps(msgs[-1], indent=1, ensure_ascii=False))
            return None
        rec = paid_call(msgs, rounds)
        calls.append(rec)
        msgs.append({"role": "assistant", "content": rec["text"]})
        goal_code = nb.tos_extract_python(rec["text"])                             # cell 52
        test = goal_tests(goal_code)
        history.append({"round": rounds, "source": f"call {rec['call']}", "goal_code": goal_code, "ok": test["ok"],
                        "first_failure": test.get("first_failure"), "groups": test.get("groups")})
        print(f"round {rounds}: goal tests {'pass' if test['ok'] else 'FAIL'}")
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SAVED / "successor_final.py", folder / "successor_final.py")    # unchanged byte copy
    (folder / "goal.py").write_bytes(goal_code.encode("utf-8"))
    (folder / "conversation.json").write_text(json.dumps({
        "messages": msgs, "saved_messages": len(conv["messages"]),
        "saved_test_history": conv["test_history"], "goal_test_history": history,
        "note": ("messages[0:4] are results/blocksworld/fresh_tos/attempt_02/conversation.json unchanged; the rest is "
                 "the goal-test feedback (notebook 03 feedback style) and the model's answers.")},
        indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    rows = [usage_row(r) for r in calls]
    with (folder / "usage.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=USAGE_FIELDS)
        w.writeheader()
        w.writerows(rows)
    result = {"attempt": ATTEMPT, "rounds": rounds, "calls": len(calls), "goal_tests_pass": test["ok"],
              "input_tokens": sum(r["input_tokens"] for r in rows), "output_tokens": sum(r["output_tokens"] for r in rows),
              "reasoning_tokens": sum(r["reasoning_tokens"] for r in rows),
              "request_seconds": round(sum(r["request_seconds"] for r in rows), 3),
              "successor_unchanged": (folder / "successor_final.py").read_bytes() == (SAVED / "successor_final.py").read_bytes(),
              "sha256": {"successor_final.py": sha(succ), "goal.py": sha(goal_code)}}
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    return result


def main(argv):
    dry = argv == ["--dry-run"]
    if argv and not dry:
        raise SystemExit("Use: generate [--dry-run]")
    check_settings()
    print(f"Deployment {config['AZURE_OPENAI_DEPLOYMENT']}; requests already sent: {requests_sent()} of {MAX_CALLS}")
    r = repair(dry_run=dry)
    if r:
        print(f"attempt 2: rounds {r['rounds']}, calls {r['calls']}, goal tests {'pass' if r['goal_tests_pass'] else 'FAIL'}, "
              f"tokens in/out/reasoning {r['input_tokens']}/{r['output_tokens']}/{r['reasoning_tokens']}")
    print(f"Requests sent in total: {requests_sent()} of {MAX_CALLS}")


if __name__ == "__main__":
    main(sys.argv[1:])
