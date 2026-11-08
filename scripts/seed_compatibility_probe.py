"""One-shot Azure Chat Completions seed compatibility probe.

Uses the project's existing Azure configuration/client. A pre-call record prevents
accidental resends, including after a timeout or interrupted process.
"""

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from scripts.game24_tot_upstream import runner


OUT = runner.ROOT / "results/game24/seed_compatibility"
RECORD = OUT / "record.json"


def request_payload(deployment):
    return {
        "model": deployment,
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "seed": 11,
        "n": 1,
        "max_completion_tokens": 256,
    }


def structured_error(error, api_key):
    body = getattr(error, "body", None)
    provider = body.get("error", body) if isinstance(body, dict) else None
    if not isinstance(provider, dict):
        provider = {}

    def scrub(value):
        if value is None:
            return None
        value = str(value).replace(api_key, "[REDACTED]")
        value = re.sub(r"\bBearer\s+\S+", "Bearer [REDACTED]", value, flags=re.I)
        value = re.sub(r"\bsk-[A-Za-z0-9_-]{12,}\b", "[REDACTED]", value)
        return value

    return {
        "exception_type": type(error).__name__,
        "http_status": getattr(error, "status_code", None),
        "provider_code": scrub(provider.get("code") or getattr(error, "code", None)),
        "provider_type": scrub(provider.get("type") or getattr(error, "type", None)),
        "provider_param": scrub(provider.get("param") or getattr(error, "param", None)),
        "provider_message": scrub(provider.get("message") or str(error)),
        "request_id": scrub(getattr(error, "request_id", None)),
    }


def classify_error(details):
    """UNSUPPORTED requires an explicit provider-side rejection of seed."""
    status = details["http_status"]
    if not isinstance(status, int) or not 400 <= status < 500:
        return "INCONCLUSIVE"
    code = (details["provider_code"] or "").lower()
    param = (details["provider_param"] or "").lower()
    message = (details["provider_message"] or "").lower()
    if param == "seed" and code in {"unsupported_parameter", "unsupported_value"}:
        return "UNSUPPORTED"
    if re.search(r"\bseed\b", message) and re.search(
        r"unsupported|not supported|not available|unrecognized|unknown parameter|not allowed",
        message,
    ):
        return "UNSUPPORTED"
    return "INCONCLUSIVE"


def write_record(record):
    temporary = RECORD.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(RECORD)


def main():
    if RECORD.exists() or OUT.exists():
        raise RuntimeError("Seed compatibility directory already exists; inspect its record. No repeat request is permitted.")

    values = runner.azure_config()
    client = runner.azure_client(values).with_options(timeout=60.0, max_retries=0)
    payload = request_payload(values["AZURE_OPENAI_DEPLOYMENT"])
    assert set(payload) == {"model", "messages", "seed", "n", "max_completion_tokens"}
    import openai

    record = {
        "classification": "STARTED_NO_AUTOMATIC_RETRY",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "request": payload,
        "api_version": values["AZURE_OPENAI_API_VERSION"],
        "endpoint": "existing project Azure endpoint (value omitted)",
        "sdk": {"package": "openai", "version": openai.__version__, "max_retries": 0, "timeout_seconds": 60},
        "omitted_request_parameters": ["temperature", "top_p", "max_tokens"],
        "response": None,
        "error": None,
        "returned_model": None,
        "system_fingerprint": None,
        "usage": None,
        "duration_seconds": None,
    }
    OUT.mkdir(parents=True)  # Exclusive; no historical directory is touched.
    with RECORD.open("x", encoding="utf-8") as handle:
        json.dump(record, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    started = time.perf_counter()
    try:
        response = client.chat.completions.create(**payload)
        record["duration_seconds"] = time.perf_counter() - started
        record["response"] = response.model_dump(mode="json")
        record["returned_model"] = response.model
        record["system_fingerprint"] = getattr(response, "system_fingerprint", None)
        record["usage"] = response.usage.model_dump(mode="json") if response.usage else None
        record["classification"] = "ACCEPTED"
        record["response_diagnostics"] = {
            "choice_count": len(response.choices),
            "finish_reasons": [choice.finish_reason for choice in response.choices],
            "empty_content": [not isinstance(choice.message.content, str) or not choice.message.content.strip() for choice in response.choices],
            "truncated": [choice.finish_reason == "length" for choice in response.choices],
        }
    except Exception as error:
        record["duration_seconds"] = time.perf_counter() - started
        record["error"] = structured_error(error, values["AZURE_OPENAI_API_KEY"])
        record["classification"] = classify_error(record["error"])
    write_record(record)
    print(record["classification"])
    print("Record:", RECORD)


if __name__ == "__main__":
    main()
