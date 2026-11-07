"""Insert only new crossword ToS audit note and five-cell upstream ToT section."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
NOTEBOOK = ROOT / "notebooks/01_awwab_game24_crosswords.ipynb"


def markdown(cell_id, content):
    return {"cell_type": "markdown", "id": cell_id, "metadata": {},
            "source": content.splitlines(keepends=True)}


def code(cell_id, content):
    return {"cell_type": "code", "execution_count": None, "id": cell_id,
            "metadata": {}, "outputs": [], "source": content.splitlines(keepends=True)}


TOS_NOTE = markdown("cw-paper-attempt5-independent-diagnostic", """#### Offline ToS semantic diagnostic (initial sources unchanged)

The saved attempt 5 successor source matches its raw GPT-6 reply. A controlled fixture confirms that it flattens the horizontal and vertical candidate lists: it can place `bbbbb` in row 0 when only row 1 permits it, and `zzzzz` in column 0 when only column 1 permits it. Its goal function checks the correct per-clue lists. The original **20/20 exact final-board result** remains intact; valid final boards do not prove every successor was legal. The initial source/safety `PASS` was not a semantic correctness finding. Attempts 2–4 use model-generated minimum-remaining-values selection; attempt 1 builds per-clue sets, which can change candidate iteration order with Python hash seeding. None of these generated bodies was edited or regenerated. See the [separate offline audit](../reports/crossword_tos_attempt5_diagnostic.md).
""")


TOT_CELLS = [
    markdown("cw-tot-upstream-intro", """### Crossword ToT — Pinned original-code DFS reproduction

This is a separate clue-only [Tree of Thoughts](https://arxiv.org/html/2305.10601v2) experiment using the [pinned repository notebook](../third_party/tree_of_thought_llm_8050e67/scripts/crosswords/search_crosswords-dfs.ipynb), environment, and prompts. It does **not** receive the ten-candidate-per-clue lists supplied to the earlier ToS and adapted ToT experiments. Thus those results are not a controlled same-input comparison. The pinned executable notebook requests eight proposal samples per state; the paper describes five. This section follows the executable notebook. The [protocol note](../reports/crossword_tot_upstream_reproduction.md) documents the source hashes, paper/repository difference, Azure adaptations, and output metric.

**A. Setup, source/data checks, and mocked offline tests — no API call.** Run the next cell. It verifies pinned source and exact local ID mapping, repeats the saved attempt 5 ToS diagnostic, and runs the new mocked tests. It loads Azure configuration without printing the API key.
"""),
    code("cw-tot-upstream-a-setup", """# OFFLINE: pinned source, IDs, ToS diagnostic, and mocked tests. No Azure request.
import importlib.util as cw_tot_importlib
import subprocess as cw_tot_subprocess
import sys as cw_tot_sys
from pathlib import Path as CWTotPath

cw_tot_root = next((p for p in [CWTotPath.cwd(), *CWTotPath.cwd().parents]
                    if (p / "scripts/crossword_tot_upstream/runner.py").exists()), None)
if cw_tot_root is None:
    raise RuntimeError("Open the aicc5102-project repository before running this cell")
cw_tot_path = cw_tot_root / "scripts/crossword_tot_upstream/runner.py"
cw_tot_spec = cw_tot_importlib.spec_from_file_location("cw_tot_upstream_runner", cw_tot_path)
cw_tot_upstream = cw_tot_importlib.module_from_spec(cw_tot_spec)
cw_tot_spec.loader.exec_module(cw_tot_upstream)
cw_tot_source = cw_tot_upstream.source_check()
cw_tot_config = cw_tot_upstream.config_from_env()
print("Pinned commit:", cw_tot_upstream.COMMIT)
print("Local IDs 0–19 map to upstream indices:", cw_tot_source["upstream_indices"])
print("Deployment:", cw_tot_config["AZURE_OPENAI_DEPLOYMENT"],
      "API version:", cw_tot_config["AZURE_OPENAI_API_VERSION"])
cw_tot_tos_audit = cw_tot_subprocess.run(
    [cw_tot_sys.executable, str(cw_tot_root / "scripts/crossword_tos_paper/audit_saved_attempt5.py")],
    cwd=cw_tot_root, text=True, capture_output=True, check=False)
print("Saved ToS attempt 5 diagnostic:\\n" + cw_tot_tos_audit.stdout + cw_tot_tos_audit.stderr)
if cw_tot_tos_audit.returncode:
    raise RuntimeError("Offline ToS diagnostic failed")
cw_tot_tests = cw_tot_subprocess.run(
    [cw_tot_sys.executable, "-m", "unittest", "discover", "-s",
     str(cw_tot_root / "scripts/crossword_tot_upstream"), "-p", "test_offline.py", "-v"],
    cwd=cw_tot_root, text=True, capture_output=True, check=False)
print(cw_tot_tests.stdout + cw_tot_tests.stderr)
if cw_tot_tests.returncode:
    raise RuntimeError("Crossword ToT offline tests failed; stop before paid cells")
print("Offline setup passed. No Azure request sent.")
"""),
    markdown("cw-tot-upstream-b-note", """**B. Live compatibility — PAID if uncached: at most one request.** The saved Game24 evidence already covers this deployment's native `n=1`, `stop=None` shape. The pinned crossword DFS additionally needs native `n=8`; the next cell checks only that missing shape, stores its raw response and usage, and reuses an identical saved probe. No temperature or explicit token cap is sent. The request is not split into smaller calls.
"""),
    code("cw-tot-upstream-b-compatibility", """# PAID if uncached: one native n=8 Azure compatibility request.
cw_tot_compatibility = cw_tot_upstream.compatibility(cw_tot_config)
print("Compatibility:", cw_tot_compatibility["status"])
if cw_tot_compatibility["status"] == "saved_error":
    print(cw_tot_compatibility["record"])
    raise RuntimeError("Saved compatibility failure; no automatic retry")
cw_tot_compat_record = cw_tot_compatibility["record"]
print("Returned model:", cw_tot_compat_record.get("returned_model"))
print("Finish reasons:", [c.get("finish_reason") for c in cw_tot_compat_record["body"].get("choices", [])])
print("Usage:", cw_tot_compat_record.get("usage"),
      "summed request seconds:", cw_tot_compat_record.get("duration_seconds"))
print("Native n=8 passed; saved n=1 evidence is reused.")
"""),
    markdown("cw-tot-upstream-c-note", """**C. ID 0 pilot and diagnostic — PAID if uncached.** The next cell runs the pinned DFS only for local ID 0. It saves every exact request/raw response, both upstream caches, the search trace, and the paper-described deepest-state board. The diagnostic shows proposal/value parsing, raw examples, search progression, independent board accuracy, API attempts, completions, tokens, and time. An incorrect board from a functioning pipeline is retained as a result. Systematic parsing or adapter failure blocks the batch; no repair or retry occurs.
"""),
    code("cw-tot-upstream-c-pilot", """# PAID if uncached: run only crossword ID 0 with pinned DFS and automatic diagnostics.
cw_tot_pilot = cw_tot_upstream.pilot(cw_tot_config)
print("Pilot status:", cw_tot_pilot["status"], cw_tot_pilot.get("failure"))
print("Search progression: visited states:", len(cw_tot_pilot.get("infos", [])),
      "first actions:", [x.get("actions") for x in cw_tot_pilot.get("infos", [])[:2]],
      "last actions:", [x.get("actions") for x in cw_tot_pilot.get("infos", [])[-2:]])
print("Parsing and raw-response examples:", cw_tot_pilot.get("diagnostics"))
print("Paper deepest-state board:", cw_tot_pilot.get("paper_deepest_board"))
print("Independent evaluation:", cw_tot_pilot.get("independent_evaluation"))
print("Oracle best-state board (separate):", cw_tot_pilot.get("oracle_best_board"))
print("API attempts, choices, tokens, request seconds:", cw_tot_pilot.get("cost"))
print("Local search seconds:", cw_tot_pilot.get("search_seconds"))
print("Batch gate:", cw_tot_pilot.get("diagnostics", {}).get("batch_gate"))
if str(cw_tot_pilot.get("diagnostics", {}).get("batch_gate", "")).startswith("BLOCK_"):
    raise RuntimeError("Pilot shows systematic format/search incompatibility; inspect saved trace before batch")
"""),
    markdown("cw-tot-upstream-d-note", """**D. Full batch on IDs 0–19 — PAID if uncached.** The next cell checks the pilot diagnostic, reuses its saved result and cache, then runs IDs 1–19 in order. Both upstream caches persist across puzzles; saved results and requests are never silently resent. Isolated timeout, server, empty, or truncated-response failures remain in the denominator and the next puzzle runs. Authentication or unsupported-parameter errors stop the batch. The pinned 100-visited-state, three-branches-per-state, and depth limits apply; there is no separate API-request cap.
"""),
    code("cw-tot-upstream-d-batch", """# PAID if uncached: run remaining local IDs 1–19; saved ID 0 pilot is reused once.
cw_tot_batch_results = cw_tot_upstream.batch(cw_tot_config)
print("Batch rows available:", len(cw_tot_batch_results))
print("Saved outcome counts:", {key: value for key, value in cw_tot_upstream.summary().items()
      if key in ("completed_search", "search_empty", "operational_failures", "systematic_stops",
                 "search_errors", "resource_limited", "not_run")})
"""),
    markdown("cw-tot-upstream-e-note", """**E. Saved-result summary — no API call or solver rerun.** The next cell reads saved files only. It keeps all 20 planned puzzles, separates the paper-described deepest-state board metric from the oracle best-state statistic, and reports compatibility, pilot, incremental batch, and batch-total resources without counting the pilot twice. Unrun values remain marked as unrun.
"""),
    code("cw-tot-upstream-e-summary", """# OFFLINE: read saved records only. No Azure request or search.
import pandas as cw_tot_pd
cw_tot_summary = cw_tot_upstream.summary()
print("Planned puzzles:", cw_tot_summary["planned_puzzles"])
print("Outcomes and independent metrics:", {k: v for k, v in cw_tot_summary.items()
      if k not in ("rows", "pilot_cost_included_in_batch", "batch_total_cost_including_pilot_once",
                   "batch_incremental_after_pilot", "compatibility_cost_separate")})
print("Compatibility cost:", cw_tot_summary["compatibility_cost_separate"])
print("Pilot cost (included once in batch total):", cw_tot_summary["pilot_cost_included_in_batch"])
print("Incremental batch cost after pilot:", cw_tot_summary["batch_incremental_after_pilot"])
print("Batch total including pilot once:", cw_tot_summary["batch_total_cost_including_pilot_once"])
display(cw_tot_pd.DataFrame(cw_tot_summary["rows"]))
"""),
]


def main():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = notebook["cells"]
    ids = [cell.get("id") for cell in cells]
    additions = [TOS_NOTE, *TOT_CELLS]
    if any(item["id"] in ids for item in additions):
        raise RuntimeError("New crossword cells already exist; refusing to replace cells")
    tos_anchor = ids.index("cw-paper-v2-attempt5-local-evaluation")
    if ids[tos_anchor + 1] != "cell-26":
        raise RuntimeError("ToS section boundary changed")
    cells[tos_anchor + 1:tos_anchor + 1] = [TOS_NOTE]
    ids = [cell.get("id") for cell in cells]
    tot_anchor = ids.index("25c47232")
    if ids[tot_anchor + 1] != "cell-32":
        raise RuntimeError("Adapted ToT section boundary changed")
    cells[tot_anchor + 1:tot_anchor + 1] = TOT_CELLS
    with NOTEBOOK.open("w", encoding="utf-8", newline="\n") as out:
        json.dump(notebook, out, indent=1, ensure_ascii=False)
        out.write("\n")
    print("Added one ToS diagnostic Markdown cell and five ToT note/code pairs")


if __name__ == "__main__":
    main()
