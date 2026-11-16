"""Check the BlocksWorld API usage numbers (item 10 of the repair list). Offline only.

Haleema's notebook counts usage with LLMMeter. Every call to LLMMeter.call adds 1 to
llm_calls and adds the tokens of the returned record - even when the record came from
the cache file results/blocksworld/<tag>/<sha>.json (no new API request). So the CSV
numbers are "calls made by the method", not "paid API requests".

Here we count, per run folder, the unique cached response files (each one = one paid
request that succeeded) and add up the usage stored inside them. Then we compare with
the per-problem CSVs.

Output: results/_derived/blocksworld_usage_audit.csv
Columns: run, csv_calls, csv_tokens, unique_response_files, tokens_from_response_files,
         difference, note
  csv_tokens / tokens_from_response_files = input (prompt) + output (completion) tokens.
  difference = csv_tokens - tokens_from_response_files.
We never edit the original CSVs.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BW = ROOT / "results" / "blocksworld"
OUT = ROOT / "results" / "_derived" / "blocksworld_usage_audit.csv"
RUNS = ["cot0_s0", "cot0_s1", "cot0_s2", "cot4_s0", "cot4_s1", "cot4_s2", "rap_s0", "rap_s1"]


def as_int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return 0


def csv_usage(run):
    path = BW / f"{run}_results.csv"
    if not path.is_file():
        return None
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {"rows": len(rows),
            "calls": sum(as_int(r["llm_calls"]) for r in rows),
            "input": sum(as_int(r["input_tokens"]) for r in rows),
            "output": sum(as_int(r["output_tokens"]) for r in rows)}


def file_usage(run):
    folder = BW / run
    files = sorted(folder.glob("*.json"))
    inp = out = no_usage = 0
    for p in files:
        rec = json.loads(p.read_text(encoding="utf-8"))
        u = rec.get("usage") or {}
        if not u:
            no_usage += 1
        inp += as_int(u.get("prompt_tokens"))
        out += as_int(u.get("completion_tokens"))
    return {"files": len(files), "input": inp, "output": out, "no_usage": no_usage}


def main():
    rows = []
    for run in RUNS:
        c, f = csv_usage(run), file_usage(run)
        file_tokens = f["input"] + f["output"]
        if c is None:
            rows.append({"run": run, "csv_calls": "unknown", "csv_tokens": "unknown",
                         "unique_response_files": f["files"], "tokens_from_response_files": file_tokens,
                         "difference": "unknown",
                         "note": "No per-problem CSV (run stopped by KeyboardInterrupt). Files = successful paid "
                                 "requests saved before the stop, including problems that never finished."})
            continue
        csv_tokens = c["input"] + c["output"]
        extra_calls = c["calls"] - f["files"]
        if extra_calls > 0:
            note = (f"{c['rows']} problems. CSV counts {extra_calls} more calls than unique saved responses: "
                    "repeated identical prompts were served from the cache but LLMMeter still counted them "
                    "as calls and added their tokens again. Paid requests = unique files (plus any failed "
                    "retries, which are not saved).")
        elif extra_calls == 0:
            note = f"{c['rows']} problems. Every counted call has its own saved response; CSV and files agree."
        else:
            note = (f"{c['rows']} problems. More saved responses than counted calls ({-extra_calls} extra files); "
                    "check for files from an earlier interrupted attempt.")
        if f["no_usage"]:
            note += f" {f['no_usage']} response files have no usage field."
        rows.append({"run": run, "csv_calls": c["calls"], "csv_tokens": csv_tokens,
                     "unique_response_files": f["files"], "tokens_from_response_files": file_tokens,
                     "difference": csv_tokens - file_tokens, "note": note})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print({k: v for k, v in r.items() if k != "note"})
    print("Saved:", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
