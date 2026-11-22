"""Paid API usage of the BlocksWorld hard set, from the saved response cache. Free and offline.

Haleema: run this on your laptop (the cache folder results/blocksworld_hard/llm_cache/ is large and is not pushed):

    python scripts/audit_blocksworld_hard_usage.py

and send (or commit) results/_derived/blocksworld_hard/usage_audit.csv.

Why: LLMMeter in the notebook counts a cache hit (the same prompt asked again) as a call and adds its saved tokens
again. So the llm_calls / token columns in the result CSVs are METHOD CALLS (incl. cache reuse), not paid requests.
Each file in llm_cache/<tag>/ is one answer that Azure returned (failed calls are never saved, so their cost is
unknown). Here we count those files per tag folder and add up the usage stored in them, then put the CSV totals
next to them when a <tag>_results.csv exists.

Columns: tag, saved_responses, input_tokens, output_tokens, reasoning_tokens, truncated (finish_reason = length),
         no_usage (files without a usage field), csv_rows, csv_method_calls, csv_input_tokens, csv_output_tokens
Nothing under results/blocksworld_hard/ is changed.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARD = ROOT / "results" / "blocksworld_hard"
CACHE = HARD / "llm_cache"
OUT = ROOT / "results" / "_derived" / "blocksworld_hard" / "usage_audit.csv"


def as_int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return 0


def main():
    if not CACHE.is_dir():
        raise SystemExit(f"{CACHE.relative_to(ROOT)} is not on this computer. Run this script where the cache is "
                         "(Haleema's laptop) and send results/_derived/blocksworld_hard/usage_audit.csv.")
    rows = []
    for folder in sorted(p for p in CACHE.iterdir() if p.is_dir()):
        r = {"tag": folder.name, "saved_responses": 0, "input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0,
             "truncated": 0, "no_usage": 0}
        for f in folder.glob("*.json"):
            rec = json.loads(f.read_text(encoding="utf-8"))
            u = rec.get("usage") or {}
            r["saved_responses"] += 1
            r["no_usage"] += int(not u)
            r["input_tokens"] += as_int(u.get("prompt_tokens"))
            r["output_tokens"] += as_int(u.get("completion_tokens"))
            r["reasoning_tokens"] += as_int((u.get("completion_tokens_details") or {}).get("reasoning_tokens"))
            r["truncated"] += int(rec.get("finish_reason") == "length")
        res = HARD / f"{folder.name}_results.csv"
        if res.is_file():
            with res.open(newline="", encoding="utf-8") as fh:
                d = list(csv.DictReader(fh))
            r.update(csv_rows=len(d), csv_method_calls=sum(as_int(x.get("llm_calls")) for x in d),
                     csv_input_tokens=sum(as_int(x.get("input_tokens")) for x in d),
                     csv_output_tokens=sum(as_int(x.get("output_tokens")) for x in d))
        else:   # e.g. tos_ours_calls (one folder for all attempts) or a run that was stopped before its CSV was written
            r.update(csv_rows="", csv_method_calls="", csv_input_tokens="", csv_output_tokens="")
        rows.append(r)
        print({k: v for k, v in r.items()})
    total = {k: sum(r[k] for r in rows) for k in ("saved_responses", "input_tokens", "output_tokens", "reasoning_tokens", "truncated")}
    print("TOTAL paid (unique saved responses):", total)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print("Saved:", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
