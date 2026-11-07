"""Insert new upstream Game24 ToT cells without modifying existing cells."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "notebooks/01_awwab_game24_crosswords.ipynb"
PREFIX = "upstream-g24-tot-"


def md(ident, value):
    return {"cell_type": "markdown", "id": PREFIX + ident, "metadata": {}, "source": value.splitlines(keepends=True)}


def code(ident, value):
    return {"cell_type": "code", "execution_count": None, "id": PREFIX + ident, "metadata": {}, "outputs": [], "source": value.splitlines(keepends=True)}


NEW = [
    md("a-purpose", '''### Game24 ToT — Original-code reproduction with Azure GPT-6

**A. Purpose and provenance (no Azure call).** This is a separate reproduction of the pinned [Princeton Tree of Thoughts repository](https://github.com/princeton-nlp/tree-of-thought-llm/tree/8050e67d0e3a0fddc424d7fa5801538722a4c4cc), commit `8050e67d0e3a0fddc424d7fa5801538722a4c4cc`, using the project’s recorded Azure GPT-6 deployment. The [original paper](https://arxiv.org/html/2305.10601) describes three intermediate Game24 thoughts and a beam of five on IDs 901–1000. The pinned `run.py` default is temperature 0.7; `models.py` defaults to the legacy `max_tokens=1000`; `scripts/game24/bfs.sh` chooses proposal generation, value evaluation, three value samples and five retained states. `Game24Task.steps=4` includes final answer generation. These settings come from different sources and are recorded separately in the manifest.

The upstream search, task, prompts, and final evaluator are imported unchanged from `third_party/tree_of_thought_llm_8050e67/`. The code splits proposal text on newlines, scores `impossible`/`likely`/`sure` as 0.001/1/20, scores repeated candidate text as zero within one evaluation step, and keeps the five highest scores in original tie order. The final-answer prompt is selected only when the parsed remaining state is `24`, even if stage four has arrived. The value cache belongs to one task object and persists across puzzles. Only the old OpenAI API boundary is replaced by `scripts/game24_tot_upstream/runner.py` for Azure calls and durable recording. The original `backoff` decorator retries indefinitely on OpenAI errors, while this adapter disables SDK retries and records a failed call as incomplete for review. No response repair, arithmetic pruning, extra prompt instruction, seed, or reasoning-effort setting is used. A separate exact-arithmetic audit runs only after upstream search.

**Token-cap update (2 November 2026).** Explicit token cap omitted; provider/model defaults apply. This differs from the upstream `max_tokens=1000` setting. The adapter still accepts that upstream wrapper argument but never forwards either `max_tokens` or `max_completion_tokens` to Azure. The revised requests use a new results directory so earlier configurations cannot be replayed into this experiment.
'''),
    md("b-config-note", '''**B. Imports and isolated configuration (no Azure call).** Run this cell from a fresh kernel. It uses only `UPSTREAM_TOT_` names so the historical notebook variables remain untouched. All paid switches start disabled. The Azure adapter omits both token-limit fields in every live call; the upstream wrapper's 1000 default is local metadata only. For a temperature or sampling adaptation, write a decision reason and use a new result directory so earlier responses are never reused.
'''),
    code("b-config", '''from pathlib import Path
import sys

UPSTREAM_TOT_ROOT = next((p for p in [Path.cwd(), *Path.cwd().parents] if (p / "data/game24/24.csv").exists()), None)
if UPSTREAM_TOT_ROOT is None:
    raise FileNotFoundError("Open this notebook inside the AICC project.")
if str(UPSTREAM_TOT_ROOT) not in sys.path:
    sys.path.insert(0, str(UPSTREAM_TOT_ROOT))
from scripts.game24_tot_upstream import runner as upstream_tot_runner

class UPSTREAM_TOT_SWITCHES:
    RUN_LIVE_COMPATIBILITY_CHECK = False
    RUN_TOT_PILOT = False
    RUN_TOT_BATCH = False
UPSTREAM_TOT_REVIEW_PILOT = False
UPSTREAM_TOT_PILOT_REVIEW_NOTE = ""
UPSTREAM_TOT_MAX_LIVE_REQUESTS = None  # Optional safety budget for each invocation.
UPSTREAM_TOT_RESULTS_DIR = UPSTREAM_TOT_ROOT / "results/game24/tot/upstream_reproduction_v2_no_token_cap"
UPSTREAM_TOT_TEMPERATURE_POLICY = "explicit"  # Explicit alternative: omit.
UPSTREAM_TOT_N_POLICY = "native"  # Explicit alternative: split into independent n=1 calls.
UPSTREAM_TOT_COMPATIBILITY_DECISION = ""

upstream_tot_runner.RESULTS = UPSTREAM_TOT_RESULTS_DIR
UPSTREAM_TOT_AZURE = upstream_tot_runner.azure_config()  # Read only; do not print secrets.
UPSTREAM_TOT_CONFIG = upstream_tot_runner.settings(
    UPSTREAM_TOT_AZURE["AZURE_OPENAI_DEPLOYMENT"],
    UPSTREAM_TOT_AZURE["AZURE_OPENAI_API_VERSION"],
    temperature_policy=UPSTREAM_TOT_TEMPERATURE_POLICY,
    n_policy=UPSTREAM_TOT_N_POLICY,
    compatibility_decision=UPSTREAM_TOT_COMPATIBILITY_DECISION,
)
print("Upstream ToT configured:", UPSTREAM_TOT_CONFIG["deployment"], UPSTREAM_TOT_CONFIG["api_version"])
print("Paid switches are disabled; no request sent.")
'''),
    md("c-source-note", '''**C. Pinned source and dataset checks (no Azure call).** Verify each vendored SHA-256 against provenance, compare all upstream rows 900–999 with project IDs 901–1000 in order, and show the exact prompt-template hashes. This only reads files; it does not create a paid request.
'''),
    code("c-source", '''UPSTREAM_TOT_MANIFEST = upstream_tot_runner.manifest(UPSTREAM_TOT_CONFIG)
assert len(UPSTREAM_TOT_MANIFEST["project_ids"]) == 100
assert UPSTREAM_TOT_MANIFEST["project_ids"] == list(range(901, 1001))
print("Pinned source hashes and all 100 ordered puzzle mappings: PASS")
print("Prompt hashes:", UPSTREAM_TOT_MANIFEST["prompt_template_sha256"])
print("Manifest will be saved before the first live check in:", upstream_tot_runner.RESULTS)
'''),
    md("d-offline-note", '''**D. Offline verification (no Azure call).** Deterministic mocks compare the adapter-driven pinned BFS with the same pinned BFS using a direct fake model. They check prompts, order, scoring, duplicates, cache lifetime, final prompt switching, evaluator behavior, ambiguous calls, and replay after interruption. They also inspect the actual mocked Azure request kwargs and exercise failure handling. Local verification on 2 November 2026: **10 tests passed; no Azure calls**. Live compatibility, pilot and batch remain **not run**.

| Condition | Adapter outcome |
| --- | --- |
| Isolated timeout or other isolated call failure | Save the failed call, mark this puzzle incomplete, continue to the next planned puzzle. |
| Empty content, missing samples, or `finish_reason=length` | Save the raw reply and diagnostics, mark this puzzle incomplete, continue. No text repair or retry. |
| Authentication, unsupported parameter, or other systematic request error | Save the failure, mark this puzzle incomplete, stop the batch. |
| Manifest/request mismatch | Stop the batch with a protocol error. |
| Safety budget or user interruption | Mark the current puzzle incomplete and stop this invocation. |

The pinned upstream client used unbounded backoff; this Azure adapter uses zero automatic retries and records failures. Response diagnostics are outside the unchanged upstream proposal and value parsers.
'''),
    code("d-offline", '''import unittest
from scripts.game24_tot_upstream import test_offline as upstream_tot_tests

UPSTREAM_TOT_SUITE = unittest.defaultTestLoader.loadTestsFromModule(upstream_tot_tests)
UPSTREAM_TOT_TEST_RESULT = unittest.TextTestRunner(verbosity=1).run(UPSTREAM_TOT_SUITE)
assert UPSTREAM_TOT_TEST_RESULT.wasSuccessful()
print("Offline upstream ToT checks passed; no Azure call sent.")
'''),
    md("e-compat-note", '''**E. Small live Azure compatibility check (paid; not run).** After reviewing the source and offline tests, set `UPSTREAM_TOT_SWITCHES.RUN_LIVE_COMPATIBILITY_CHECK = True` in cell B and run this cell once. It probes temperature 0.7, three independent value samples, and `stop`, with no explicit token cap. It saves raw replies, usage, finish reasons, returned model and failures to `compatibility.json`. The batch remains blocked unless this exact manifest passes. If it fails, review the saved record, choose a documented temperature or sampling policy, and use a new result directory before a new probe.
'''),
    code("e-compat", '''if UPSTREAM_TOT_SWITCHES.RUN_LIVE_COMPATIBILITY_CHECK:
    UPSTREAM_TOT_COMPAT_RESULT = upstream_tot_runner.compatibility_check(UPSTREAM_TOT_CONFIG)
    print("Compatibility:", UPSTREAM_TOT_COMPAT_RESULT["status"])
else:
    print("Live compatibility check: not run (switch is False).")
'''),
    md("f-pilot-note", '''**F. One-puzzle development pilot (paid; not run).** Uses upstream index 0, project ID 1, outside the 100-puzzle subset. It calls the unchanged upstream search and evaluator with the compatible Azure boundary. Each request and raw response is saved immediately. Run only after the compatibility record passes. A wrong answer is a completed pilot outcome, not automatically an implementation failure.
'''),
    code("f-pilot", '''if UPSTREAM_TOT_SWITCHES.RUN_TOT_PILOT:
    UPSTREAM_TOT_PILOT_SUMMARY, _ = upstream_tot_runner.run_pilot(
        UPSTREAM_TOT_CONFIG, max_live_requests=UPSTREAM_TOT_MAX_LIVE_REQUESTS
    )
    print("Pilot record:", upstream_tot_runner.puzzle_folder(0) / "result.json")
else:
    print("Development pilot: not run (switch is False).")
'''),
    md("g-review-note", '''**G. Pilot review and readiness (no Azure call).** Read the saved pilot trace, call counts and upstream/secondary scores. Review the prompt order and raw replies yourself. Set `UPSTREAM_TOT_REVIEW_PILOT = True` and write a short review note in cell B only when the implementation is ready. This records the pilot file hash; the batch checks that the reviewed pilot has not changed. Success on the puzzle is not required.
'''),
    code("g-review", '''UPSTREAM_TOT_PILOT_FILE = upstream_tot_runner.puzzle_folder(0) / "result.json"
if UPSTREAM_TOT_PILOT_FILE.exists():
    UPSTREAM_TOT_PILOT_RECORD = upstream_tot_runner.read_json(UPSTREAM_TOT_PILOT_FILE)
    print("Pilot status:", UPSTREAM_TOT_PILOT_RECORD["status"])
    print("Upstream any:", UPSTREAM_TOT_PILOT_RECORD["upstream_any"])
    print("Secondary exact any:", UPSTREAM_TOT_PILOT_RECORD["secondary_any"])
    print("Recorded calls:", UPSTREAM_TOT_PILOT_RECORD["request_count"])
else:
    print("Pilot review: not run; no completed pilot record.")
if UPSTREAM_TOT_REVIEW_PILOT:
    upstream_tot_runner.mark_pilot_reviewed(UPSTREAM_TOT_PILOT_REVIEW_NOTE)
    print("Pilot review recorded; batch gate is ready.")
'''),
    md("h-batch-note", '''**H. Full 100-puzzle batch (paid; not run).** After compatibility passes and the pilot is reviewed, set `UPSTREAM_TOT_SWITCHES.RUN_TOT_BATCH = True` in cell B. The pinned BFS processes upstream indices 900–999 (project IDs 901–1000). It saves each request before sending, every raw response immediately, and each completed puzzle; progress prints one short line per puzzle. On restart, rerun B/C, then H: recorded calls replay through the original search to restore the value cache across puzzles, and only missing calls are sent. Completed incorrect answers are replayed, never silently retried. Isolated failures remain incomplete; authentication or parameter failures stop the batch. A safety budget stop is incomplete. Interrupt the VS Code cell to cancel; no background worker is started.
'''),
    code("h-batch", '''if UPSTREAM_TOT_SWITCHES.RUN_TOT_BATCH:
    UPSTREAM_TOT_BATCH_SUMMARY, _ = upstream_tot_runner.run_batch(
        UPSTREAM_TOT_CONFIG, max_live_requests=UPSTREAM_TOT_MAX_LIVE_REQUESTS
    )
    print("Batch summary:", UPSTREAM_TOT_BATCH_SUMMARY)
else:
    print("Full 100-puzzle batch: not run (switch is False).")
'''),
    md("i-summary-note", '''**I. Offline results summary (no Azure call).** Read only the new reproduction directory. Upstream `test_output` and the original mean/any aggregation are the primary metrics. The exact-arithmetic expression audit is secondary and never changes search. Planned IDs stay in the denominator; incomplete cases are listed separately. Request and completion counts differ because value calls ask for three samples. No live results exist yet; this cell prints the current counts and a copyable note after the pilot or batch.
'''),
    code("i-summary", '''UPSTREAM_TOT_CURRENT, UPSTREAM_TOT_ROWS = upstream_tot_runner.summarize()
print(UPSTREAM_TOT_CURRENT)
UPSTREAM_TOT_INCOMPLETE_IDS = [row["project_id"] for row in UPSTREAM_TOT_ROWS if row["status"] == "incomplete"]
print("Incomplete IDs:", "all not started" if UPSTREAM_TOT_CURRENT["completed"] == 0 and UPSTREAM_TOT_CURRENT["requests_sent"] == 0 else UPSTREAM_TOT_INCOMPLETE_IDS)
UPSTREAM_TOT_COMPLETE_METRIC = (
    "not available" if UPSTREAM_TOT_CURRENT["completed"] == 0 else
    f"any={UPSTREAM_TOT_CURRENT['upstream_any_over_completed']:.3f}, "
    f"average={UPSTREAM_TOT_CURRENT['upstream_average_over_completed']:.3f}"
)
UPSTREAM_TOT_COPYABLE_NOTE = (
    f"Original-code Game24 ToT with Azure GPT-6: {UPSTREAM_TOT_CURRENT['completed']}/100 completed; "
    f"{UPSTREAM_TOT_CURRENT['incomplete']}/100 incomplete. "
    f"Original upstream aggregation over completed: {UPSTREAM_TOT_COMPLETE_METRIC}. "
    f"Upstream any/average over planned: {UPSTREAM_TOT_CURRENT['upstream_any_over_planned']:.3f}/"
    f"{UPSTREAM_TOT_CURRENT['upstream_average_over_planned']:.3f}. "
    f"Secondary exact any/average: {UPSTREAM_TOT_CURRENT['secondary_any_over_planned']:.3f}/"
    f"{UPSTREAM_TOT_CURRENT['secondary_average_over_planned']:.3f}. "
    f"Requests sent: {UPSTREAM_TOT_CURRENT['requests_sent']}; responses recorded: {UPSTREAM_TOT_CURRENT['responses_recorded']}; "
    f"completions: {UPSTREAM_TOT_CURRENT['completions_received']}; prompt/completion tokens: "
    f"{UPSTREAM_TOT_CURRENT['prompt_tokens']}/{UPSTREAM_TOT_CURRENT['completion_tokens']}; "
    f"summed request time: {UPSTREAM_TOT_CURRENT['request_seconds']:.1f}s; "
    f"failed/ambiguous requests: {UPSTREAM_TOT_CURRENT['failed_requests']}/"
    f"{UPSTREAM_TOT_CURRENT['ambiguous_requests']}; flagged responses: "
    f"{UPSTREAM_TOT_CURRENT['response_diagnostic_calls']}; failures: {UPSTREAM_TOT_CURRENT['failure_reasons']}. "
    "The Azure API boundary and bounded zero-retry policy differ from the legacy OpenAI client. "
    "The explicit token cap is omitted; any temperature or n adaptation is recorded in the manifest."
)
print("\\nCopyable results note:\\n", UPSTREAM_TOT_COPYABLE_NOTE)
'''),
]


def main():
    original = json.loads(PATH.read_text(encoding="utf-8"))
    old_cells = original["cells"]
    assert not any(cell["id"].startswith(PREFIX) for cell in old_cells)
    before = [json.dumps(cell, sort_keys=True, ensure_ascii=False) for cell in old_cells]
    positions = {cell["id"]: i for i, cell in enumerate(old_cells)}
    insertion = positions["audit-g24-cot"]
    assert "Adapted Game24 ToT" in "".join(old_cells[positions["5b98dde7"]]["source"])
    assert "Game24 CoT final batch" in "".join(old_cells[insertion]["source"])
    original["cells"] = old_cells[:insertion] + NEW + old_cells[insertion:]
    after_existing = [json.dumps(cell, sort_keys=True, ensure_ascii=False) for cell in original["cells"] if not cell["id"].startswith(PREFIX)]
    assert before == after_existing
    PATH.write_text(json.dumps(original, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Inserted", len(NEW), "cells before", old_cells[insertion]["id"])


if __name__ == "__main__":
    main()
