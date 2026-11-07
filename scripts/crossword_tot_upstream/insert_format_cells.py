"""Append the separate value-format workflow without altering historical cells."""

import json
from pathlib import Path


NOTEBOOK = Path(__file__).resolve().parents[2] / "notebooks/01_awwab_game24_crosswords.ipynb"


def md(cell_id, body):
    return {"cell_type": "markdown", "id": cell_id, "metadata": {},
            "source": body.splitlines(keepends=True)}


def code(cell_id, body):
    return {"cell_type": "code", "execution_count": None, "id": cell_id,
            "metadata": {}, "outputs": [], "source": body.splitlines(keepends=True)}


DIAGNOSIS = md("cw-tot-original-pilot-format-diagnosis-note", """**Saved original-code pilot diagnosis (offline):** The ID 0 pilot is now saved. It reached an exact reference board among 17 visited states but ended on one saved 120-second API timeout, so its status remains `OPERATIONAL_FAILURE`. All 27 successful evaluator replies failed the pinned exact-last-line `sure`/`maybe`/`impossible` check; every upstream prune count stayed zero. The proposal parser did work. Network-disabled replay reproduced the exact calls, states, and caches. `BLOCK_SYSTEMATIC_FORMAT` is therefore retained for this original-code arm. See the [offline diagnosis](../reports/crossword_tot_pilot_format_diagnosis.md). A separate formatting arm appears below; it does not replace or repair this original result.
""")


CELLS = [
    md("cw-tot-format-intro", """### Crossword ToT — Separate minimal evaluator-format adaptation

This arm keeps the pinned prompts, `n=8` proposals, proposal parser, DFS, caches, and search limits. Only an unambiguous `n=1` evaluator label at a constrained position is handed to the unchanged upstream last-line parser as lowercase `sure`, `maybe`, or `impossible`. Raw text stays saved; ambiguous text passes through unchanged. Exact matching original-pilot request/response pairs can be linked and reused without new API cost. The original saved timeout is linked as an error and **never automatically resent**. Results and costs go to a [separate directory](../results/crosswords/tot/upstream_dfs_value_format_v1/) and are not pooled with the original-code pilot.

**F. Offline diagnosis and saved-response replay — no API call.** Run the next cell. It checks the pinned parser's zero labels, the strict formatting rule's labels, exact original replay, and where the adapted search first needs a new response. It does not write an experiment result or send a request.
"""),
    code("cw-tot-format-f-offline-audit", """# OFFLINE: saved-response replay and strict label audit. No Azure request.
import importlib.util as cw_tot_fmt_importlib
from pathlib import Path as CWTotFmtPath

cw_tot_fmt_root = next((p for p in [CWTotFmtPath.cwd(), *CWTotFmtPath.cwd().parents]
                        if (p / "scripts/crossword_tot_upstream/format_adaptation.py").exists()), None)
if cw_tot_fmt_root is None:
    raise RuntimeError("Open the aicc5102-project repository before running this cell")
cw_tot_fmt_path = cw_tot_fmt_root / "scripts/crossword_tot_upstream/format_adaptation.py"
cw_tot_fmt_spec = cw_tot_fmt_importlib.spec_from_file_location("cw_tot_value_format", cw_tot_fmt_path)
cw_tot_value_format = cw_tot_fmt_importlib.module_from_spec(cw_tot_fmt_spec)
cw_tot_fmt_spec.loader.exec_module(cw_tot_value_format)
cw_tot_format_audit = cw_tot_value_format.offline_audit()
print("Original status/gate:", cw_tot_format_audit["original_pilot_status"],
      cw_tot_format_audit["original_pilot_gate"])
print("Raw upstream labels:", cw_tot_format_audit["upstream_recognized"],
      "of", cw_tot_format_audit["value_responses"])
print("Strict formatting labels:", cw_tot_format_audit["strict_format_labels"])
print("Original replay:", cw_tot_format_audit["original_replay"])
print("Adapted read-only replay:", cw_tot_format_audit["adapted_read_only_replay"])
print("Saved timeout (never resent):", cw_tot_format_audit["original_timeout"])
assert cw_tot_format_audit["original_replay"]["infos_identical"]
assert cw_tot_format_audit["original_replay"]["caches_identical"]
assert cw_tot_format_audit["upstream_recognized"] == 0
print("Offline audit complete. The separate format pilot is the next live cell.")
"""),
    md("cw-tot-format-g-note", """**G. Separate value-format ID 0 pilot — PAID only for unmatched new requests.** Running the next cell performs the adapted pilot. It reuses exact matching saved original responses at zero new API cost, normalizes only unambiguous evaluator labels, and saves any new raw Azure calls separately. A match to the original timeout stops as a saved operational failure without resending it. The adapted pilot has its own batch safeguard. No original record is overwritten.
"""),
    code("cw-tot-format-g-pilot", """# PAID if new prompts arise: separate value-format pilot on ID 0 only.
cw_tot_fmt_config = cw_tot_value_format.upstream.config_from_env()
cw_tot_format_pilot = cw_tot_value_format.pilot(cw_tot_fmt_config)
print("Format-adapted pilot status:", cw_tot_format_pilot["status"],
      cw_tot_format_pilot.get("failure"))
print("Visited states:", len(cw_tot_format_pilot.get("infos", [])),
      "diagnostics:", cw_tot_format_pilot.get("diagnostics"))
print("Paper deepest board:", cw_tot_format_pilot.get("paper_deepest_board"))
print("Independent evaluation:", cw_tot_format_pilot.get("independent_evaluation"))
print("New API cost and saved-response reuse:", cw_tot_format_pilot.get("cost"))
print("Batch gate:", cw_tot_format_pilot.get("diagnostics", {}).get("batch_gate"))
if str(cw_tot_format_pilot.get("diagnostics", {}).get("batch_gate", "")).startswith("BLOCK_"):
    raise RuntimeError("Format-adapted pilot is blocked; inspect its saved trace before batch")
"""),
    md("cw-tot-format-h-note", """**H. Separate value-format batch — PAID if uncached; do not run until the adapted pilot is reviewed.** This cell runs IDs 1–19 only after the adapted pilot's own diagnostic gate passes. It reuses its saved ID 0 once, preserves cross-puzzle caches, and keeps all failures in the planned denominator. The original-code batch gate remains untouched.
"""),
    code("cw-tot-format-h-batch", """# PAID if uncached: separate format-adapted IDs 1–19 after its pilot gate.
cw_tot_fmt_config = cw_tot_value_format.upstream.config_from_env()
cw_tot_format_batch = cw_tot_value_format.batch(cw_tot_fmt_config)
print("Format-adapted batch rows available:", len(cw_tot_format_batch))
print("Summary:", {k: v for k, v in cw_tot_value_format.summary().items()
      if k in ("completed_search", "search_empty", "operational_failures", "systematic_stops",
               "not_run", "paper_deepest_exact_boards", "reused_original_responses")})
"""),
    md("cw-tot-format-i-note", """**I. Separate saved-result summary — no API call or solver rerun.** This reads the format arm only and reports new API usage apart from linked original responses. The original pilot result and compatibility cost remain in their own records.
"""),
    code("cw-tot-format-i-summary", """# OFFLINE: format-adaptation saved files only.
import pandas as cw_tot_fmt_pd
cw_tot_format_summary = cw_tot_value_format.summary()
print("Planned / unrun:", cw_tot_format_summary["planned_puzzles"], cw_tot_format_summary["not_run"])
print("Primary and oracle board metrics:",
      cw_tot_format_summary["paper_deepest_exact_boards"],
      cw_tot_format_summary["oracle_best_exact_boards"])
print("Reused original responses/errors:", cw_tot_format_summary["reused_original_responses"],
      cw_tot_format_summary["reused_original_errors"])
print("New pilot cost:", cw_tot_format_summary["pilot_cost_included_in_batch"])
print("New incremental batch cost:", cw_tot_format_summary["batch_incremental_after_pilot"])
print("New batch total including pilot once:", cw_tot_format_summary["batch_total_cost_including_pilot_once"])
display(cw_tot_fmt_pd.DataFrame(cw_tot_format_summary["rows"]))
"""),
]


def main():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = notebook["cells"]
    ids = [cell.get("id") for cell in cells]
    added = [DIAGNOSIS, *CELLS]
    if any(cell["id"] in ids for cell in added):
        raise RuntimeError("Format diagnosis/adaptation cells already exist")
    pilot_index = ids.index("cw-tot-upstream-c-pilot")
    if ids[pilot_index + 1] != "cw-tot-upstream-d-note":
        raise RuntimeError("Original pilot/batch boundary changed")
    cells[pilot_index + 1:pilot_index + 1] = [DIAGNOSIS]
    ids = [cell.get("id") for cell in cells]
    summary_index = ids.index("cw-tot-upstream-e-summary")
    if ids[summary_index + 1] != "cell-32":
        raise RuntimeError("Original crossword comparison boundary changed")
    cells[summary_index + 1:summary_index + 1] = CELLS
    with NOTEBOOK.open("w", encoding="utf-8", newline="\n") as out:
        json.dump(notebook, out, indent=1, ensure_ascii=False)
        out.write("\n")
    print("Appended diagnosis and separate format-adaptation direct-run cells")


if __name__ == "__main__":
    main()
