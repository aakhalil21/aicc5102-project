"""Append only the attempt-5 feedback and local evaluation cells."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
NOTEBOOK = ROOT / "notebooks/01_awwab_game24_crosswords.ipynb"


def cell(kind, cell_id, source):
    common = {"cell_type": kind, "id": cell_id, "metadata": {},
              "source": source.splitlines(keepends=True)}
    if kind == "code":
        common.update({"execution_count": None, "outputs": []})
    return common


NEW = [
    cell("markdown", "cw-paper-v2-attempt5-revision-note", """### Crossword ToS — Attempt 5 feedback revision

The five initial successor/goal conversations use the published Appendix B.2 initial user turns, with new GPT-6 replies. The local DFS follows Appendix A's pop order, closed-state key, and successor order; its separate runnable copy corrects only the printed reconstruction lookup from `_str(current)` to `str(current)`. Azure GPT-6, provider-default generation parameters, no SDK retries, the request timeout, isolated execution, and the external 300-second limit are documented adaptations. Exact identity of the historical per-clue candidate lists remains unverified.

All five initial source/safety checks passed, but that PASS does **not** establish semantic correctness. Controlled offline fixtures show that attempt 5's successor pools candidates across clues: it places `bbbbb` in row 0 when row 0 permits only `aaaaa` and row 1 permits `bbbbb`, and can place `zzzzz` in column 0 when only column 1 permits it. Its goal function checks membership per clue. Attempts 1–4 did not show this issue in the same fixtures. The original attempt 5 **20/20 exact final-board result** and all ten initial generation calls remain intact. This feedback is based on a defect discovered during evaluation and creates a separately named corrected revision; it is not part of the untouched initial run. The paper's Run 5 feedback concerned a different goal-test `None` error and is not reused here.

**Feedback generation — PAID if uncached: one Azure request.** Run the next cell after the six-step initial workflow. It reuses attempt 5's saved conversation, sends one specific correction request, and saves request, raw response, usage, and any error under `attempt_05_feedback_revision_01`. Original generation cost and incremental feedback cost are printed separately. A saved error or ambiguous request is not retried.
"""),
    cell("code", "cw-paper-v2-attempt5-feedback", """# PAID if uncached: one explicit feedback request to the same Azure GPT-6 deployment.
import sys as cw_paper_revision_sys
cw_paper_revision_dir = str(cw_paper_root / "scripts/crossword_tos_paper")
if cw_paper_revision_dir not in cw_paper_revision_sys.path:
    cw_paper_revision_sys.path.insert(0, cw_paper_revision_dir)
import attempt5_revision as cw_paper_revision
from openai import AzureOpenAI as CWPaperRevisionAzureOpenAI

cw_paper_revision_client = CWPaperRevisionAzureOpenAI(
    api_key=cw_paper_config["AZURE_OPENAI_API_KEY"],
    azure_endpoint=cw_paper_config["AZURE_OPENAI_ENDPOINT"],
    api_version=cw_paper_config["AZURE_OPENAI_API_VERSION"],
    max_retries=0, timeout=120.0,
)

cw_paper_feedback_call = cw_paper_revision.generate(cw_paper_revision_client, cw_paper_config)
print("Feedback status:", cw_paper_feedback_call["status"])
if cw_paper_feedback_call["status"] == "saved_error":
    print("Saved error:", cw_paper_feedback_call["record"])
else:
    cw_paper_feedback_record = cw_paper_feedback_call["record"]
    cw_paper_feedback_choices = cw_paper_feedback_record["body"].get("choices") or []
    print("Model:", cw_paper_feedback_record.get("returned_model"),
          "finish reasons:", [choice.get("finish_reason") for choice in cw_paper_feedback_choices])
    print("Raw generated reply:")
    print((cw_paper_revision.FOLDER / "01_successor_feedback_raw_response.txt").read_text(encoding="utf-8"))
print("Original attempt 5 generation cost:", {k: cw_paper_runner.summarize()[4][k]
      for k in ("generation_api_attempts", "generation_successful_responses",
                "generation_input_tokens", "generation_output_tokens",
                "generation_total_recorded_tokens", "generation_request_seconds")})
print("Incremental feedback cost:", cw_paper_revision.costs())
"""),
    cell("markdown", "cw-paper-v2-attempt5-evaluation-note", """**Corrected local evaluation — no API call.** Run the next cell after feedback generation. It extracts the revised successor without editing its body, checks the saved response and source, reuses the original goal only if its hash and interface remain valid, and runs the isolated controlled semantic fixtures. A failed source/semantic check is saved and stops corrected puzzle evaluation. If checks pass, the key-aligned Appendix A DFS evaluates IDs 0–19 locally, saves results separately, and compares them with original attempt 5. No original result is overwritten or silently replaced.
"""),
    cell("code", "cw-paper-v2-attempt5-local-evaluation", """# LOCAL ONLY: source/semantic checks, then corrected IDs 0–19 if they pass.
cw_paper_revision_check = cw_paper_revision.check()
print("Revised successor check:", cw_paper_revision_check["status"],
      cw_paper_revision_check.get("reason", ""))
print("Selected functions:", cw_paper_revision_check.get("successor_selection"),
      cw_paper_revision_check.get("reused_original_goal"))
print("Controlled semantic fixtures:", cw_paper_revision_check.get("semantic_fixtures"))
cw_paper_revision_summary = cw_paper_revision.evaluate(
    cw_paper_evaluator, cw_paper_by_id, cw_paper_board_references)
print("Original attempt 5 versus separate corrected revision:", cw_paper_revision_summary)
"""),
]


def main():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = notebook["cells"]
    ids = [item.get("id") for item in cells]
    new_ids = [item["id"] for item in NEW]
    if any(item in ids for item in new_ids):
        raise RuntimeError("Revision cells already exist; no replacement allowed")
    anchor = ids.index("cw-paper-v2-step6-summary")
    if ids[anchor + 1] != "cell-26":
        raise RuntimeError("Historical notebook boundary changed")
    cells[anchor + 1:anchor + 1] = NEW
    with NOTEBOOK.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(notebook, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
    print("Appended two action cells and their Markdown instructions")


if __name__ == "__main__":
    main()
