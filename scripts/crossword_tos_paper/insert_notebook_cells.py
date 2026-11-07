"""Replace only the new crossword paper section with its six-cell workflow."""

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


CELLS = [
    markdown("cw-paper-v2-step1-note", """### Crossword ToS — Published-prompt and Appendix A reproduction with Azure GPT-6

**1. Setup and offline checks — no API call.** Run the next cell from this repository. It loads the existing independent evaluator without executing historical notebook cells, checks the 20 source mappings, and runs mock/offline tests. The five exact initial [Appendix B.2](https://arxiv.org/html/2404.11833v3) prompts and [Appendix A](https://arxiv.org/html/2404.11833v3) DFS are saved separately. The printed DFS reconstruction key is inconsistent for 2D grids; the documented one-line reconstruction correction is used only for runnable search. See the [reproduction note](../reports/crossword_tos_paper_reproduction.md). The paper's fixed example lists match evaluation ID 0. No published GPT-4 function body is used as a fresh GPT-6 response.
"""),
    code("cw-paper-v2-step1-setup", """# OFFLINE: setup and mocked checks. No Azure request or crossword search.
import importlib.util as cw_paper_importlib
import subprocess as cw_paper_subprocess
import sys as cw_paper_sys
from pathlib import Path as CWPaperPath
from dotenv import dotenv_values as cw_paper_dotenv_values

cw_paper_root = next((p for p in [CWPaperPath.cwd(), *CWPaperPath.cwd().parents]
                      if (p / "scripts/crossword_tos_paper/runner.py").exists()), None)
if cw_paper_root is None:
    raise RuntimeError("Open the aicc5102-project folder before running this cell.")
cw_paper_module_path = cw_paper_root / "scripts/crossword_tos_paper/runner.py"
cw_paper_spec = cw_paper_importlib.spec_from_file_location("cw_paper_runner", cw_paper_module_path)
cw_paper_runner = cw_paper_importlib.module_from_spec(cw_paper_spec)
cw_paper_spec.loader.exec_module(cw_paper_runner)
cw_paper_inputs, cw_paper_references, cw_paper_hashes = cw_paper_runner.load_inputs()
cw_paper_evaluator, cw_paper_by_id, cw_paper_board_references, cw_paper_evaluator_hash = cw_paper_runner.load_existing_evaluation_context()
assert [item["id"] for item in cw_paper_inputs] == list(range(20))
assert len(cw_paper_by_id) == len(cw_paper_board_references) == 20
for cw_paper_item in cw_paper_inputs:
    cw_paper_id = cw_paper_item["id"]
    cw_paper_slots = cw_paper_item["horizontal_answers"] + cw_paper_item["vertical_answers"]
    cw_paper_labels = [f"h{i}" for i in range(1, 6)] + [f"v{i}" for i in range(1, 6)]
    assert cw_paper_by_id[cw_paper_id]["candidates"] == {
        label: tuple(word.upper() for word in words)
        for label, words in zip(cw_paper_labels, cw_paper_slots)
    }
    if "CW_BY_ID" in globals():
        assert CW_BY_ID[cw_paper_id]["candidates"] == cw_paper_by_id[cw_paper_id]["candidates"]

cw_paper_config = dict(config) if "config" in globals() else dict(cw_paper_dotenv_values(cw_paper_root / ".env"))
for cw_paper_key in ("AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION"):
    if not cw_paper_config.get(cw_paper_key):
        raise RuntimeError("Missing Azure configuration: " + cw_paper_key)

def cw_paper_get_client():
    if "tos_client" in globals():
        return tos_client
    from openai import AzureOpenAI
    return AzureOpenAI(api_key=cw_paper_config["AZURE_OPENAI_API_KEY"],
                       azure_endpoint=cw_paper_config["AZURE_OPENAI_ENDPOINT"],
                       api_version=cw_paper_config["AZURE_OPENAI_API_VERSION"],
                       max_retries=0, timeout=120.0)

cw_paper_tests = cw_paper_subprocess.run(
    [cw_paper_sys.executable, "-m", "unittest", "discover", "-s",
     str(cw_paper_root / "scripts/crossword_tos_paper"), "-p", "test_offline.py", "-v"],
    text=True, capture_output=True, cwd=cw_paper_root,
)
print(cw_paper_tests.stdout + cw_paper_tests.stderr)
if cw_paper_tests.returncode:
    raise RuntimeError("Crossword paper offline checks failed; stop before paid generation.")
print("Ready: 20 mapped inputs, existing evaluator, five published prompt pairs. No API request sent.")
"""),
    markdown("cw-paper-v2-step2-note", """**2. Generate attempt 1 successor and goal — PAID: up to two API calls.** Run the next cell once. It starts a fresh conversation with the B.2.1 successor prompt, then uses that saved GPT-6 reply and the published Run 1 goal request. Matching saved responses cost zero on rerun. A failed, truncated, or ambiguous call is retained and stops this attempt; no corrective feedback or retry is automatic. The cell displays raw text, finish reasons, model and usage.
"""),
    code("cw-paper-v2-step2-generate1", """# PAID when uncached: at most two Azure calls for attempt 1.
cw_paper_pair_1 = cw_paper_runner.generate_pair(1, cw_paper_get_client(), cw_paper_config)
cw_paper_runner.describe_attempt(1)
if cw_paper_pair_1["status"] != "READY":
    raise RuntimeError("Attempt 1 generation stopped: " + cw_paper_pair_1.get("reason", "inspect saved records"))
print("Attempt 1 pair saved. Next: code checks and local ID 0 pilot.")
"""),
    markdown("cw-paper-v2-step3-note", """**3. Check attempt 1 and run the ID 0 pilot — LOCAL, no API call.** The next cell detects the generated function names and state/horizontal/vertical parameters from the saved source. It rejects ambiguous signatures, unsafe imports or operations, edited source, and incomplete replies before executing code. The pilot runs in a separate temporary working process with a recorded 300-second limit. It reports the raw functions, checks, goal status, candidate consistency, letter/word accuracy, exact reference-board match, usage and timings. A complete, independently candidate-consistent board is required before step 4; exact reference-board match is reported separately.
"""),
    code("cw-paper-v2-step3-pilot1", """# LOCAL: saved-code checks and ID 0 pilot. No Azure request.
cw_paper_check_1 = cw_paper_runner.check_attempt(1)
cw_paper_runner.describe_attempt(1, cw_paper_check_1)
if cw_paper_check_1["status"] != "PASS":
    raise RuntimeError("Attempt 1 source check failed: " + cw_paper_check_1["reason"])
cw_paper_pilot_1 = cw_paper_runner.run_puzzle(
    1, 0, cw_paper_evaluator, cw_paper_by_id[0], cw_paper_board_references[0],
    allow_evaluation=True,
)
print("Pilot search:", cw_paper_pilot_1["status"],
      "expanded:", cw_paper_pilot_1.get("expanded_states"),
      "generated:", cw_paper_pilot_1.get("generated_successors"),
      "local seconds:", cw_paper_pilot_1.get("search_seconds"),
      "validation seconds:", cw_paper_pilot_1.get("validation_seconds"))
print("Pilot board:", cw_paper_pilot_1.get("board"))
print("Independent validation:", cw_paper_pilot_1.get("evaluation"))
cw_paper_runner.assert_pilot_gate(cw_paper_evaluator, cw_paper_by_id[0], cw_paper_board_references[0])
print("Pilot gate passed. Step 4 may generate attempts 2–5.")
"""),
    markdown("cw-paper-v2-step4-note", """**4. Generate and check attempts 2–5 — PAID: up to eight API calls.** The next cell first verifies the saved attempt 1 pilot, before any new request. Each new run starts an independent B.2 conversation with its own successor and goal turns. It prints raw replies, finish reasons, usage, detected function names and check outcomes. A failed implementation remains recorded and appears in the summary; the cell continues to the next run for an isolated model/API failure. Authentication and unsupported-request errors stop the cell. Optional feedback remains a separate, explicitly invoked `cw_paper_runner.feedback_step(...)` call and is never sent here.
"""),
    code("cw-paper-v2-step4-generate2to5", """# PAID when uncached: at most eight Azure calls, gated by the saved ID 0 pilot.
cw_paper_runner.assert_pilot_gate(cw_paper_evaluator, cw_paper_by_id[0], cw_paper_board_references[0])
cw_paper_later_results = []
for cw_paper_run in range(2, 6):
    cw_paper_pair = cw_paper_runner.generate_pair(
        cw_paper_run, cw_paper_get_client(), cw_paper_config, check_after=True,
    )
    cw_paper_later_results.append(cw_paper_pair)
    cw_paper_runner.describe_attempt(cw_paper_run, cw_paper_pair.get("check"))
    print("Attempt", cw_paper_run, "status:", cw_paper_pair["status"], cw_paper_pair.get("reason", ""))
print("Generation/check statuses:", [(r["attempt"], r["status"]) for r in cw_paper_later_results])
"""),
    markdown("cw-paper-v2-step5-note", """**5. Evaluate all five implementations on IDs 0–19 — LOCAL, no API call.** The next cell reuses the saved ID 0 pilot, then runs the same key-aligned Appendix A DFS for each implementation that passed source checks. A failed or ungenerated implementation stays in the planned 20-puzzle denominator and is labelled in the summary. Exhaustion, external resource limits and errors remain distinct. Search time and independent validation time are saved per puzzle, apart from one-time generation costs.
"""),
    code("cw-paper-v2-step5-evaluate", """# LOCAL: up to 100 planned puzzle evaluations. No Azure request.
cw_paper_runner.assert_pilot_gate(cw_paper_evaluator, cw_paper_by_id[0], cw_paper_board_references[0])
for cw_paper_run in range(1, 6):
    cw_paper_folder = cw_paper_runner.attempt_folder(cw_paper_run)
    cw_paper_check_path = cw_paper_folder / "auto_check.json"
    if not cw_paper_check_path.exists():
        print(f"Attempt {cw_paper_run}: not generated/checked; 20 planned slots remain unrun")
        continue
    cw_paper_check = cw_paper_runner.read_json(cw_paper_check_path)
    if cw_paper_check["status"] != "PASS":
        print(f"Attempt {cw_paper_run}: source check failed; 20 planned slots remain unrun: {cw_paper_check.get('reason')}")
        continue
    for cw_paper_id in range(20):
        cw_paper_result = cw_paper_runner.run_puzzle(
            cw_paper_run, cw_paper_id, cw_paper_evaluator,
            cw_paper_by_id[cw_paper_id], cw_paper_board_references[cw_paper_id],
            allow_evaluation=True,
        )
        print(f"Attempt {cw_paper_run}, ID {cw_paper_id:02d}: {cw_paper_result['status']}", flush=True)
print("Local evaluation finished. Run step 6 for the saved summary.")
"""),
    markdown("cw-paper-v2-step6-note", """**6. Display the saved summary — no API call or search.** The next cell reads all five attempt folders, keeping failures and unrun puzzles in each planned denominator. It separates generation API attempts, successful responses, completion choices, tokens and summed request time from local search and validation time. No new crossword result is claimed until its saved record exists.
"""),
    code("cw-paper-v2-step6-summary", """# SAVED FILES ONLY: no Azure request and no puzzle search.
import pandas as cw_paper_pd
cw_paper_summary = cw_paper_pd.DataFrame(cw_paper_runner.summarize())
display(cw_paper_summary)
print("Generation costs, local search seconds, and independent validation seconds are separate columns.")
"""),
]


def main():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = notebook["cells"]
    old_section = [i for i, cell in enumerate(cells) if cell.get("id", "").startswith("cw-paper-")]
    if not old_section or old_section != list(range(old_section[0], old_section[-1] + 1)):
        raise RuntimeError("Expected one contiguous new crossword paper section")
    start, stop = old_section[0], old_section[-1] + 1
    if cells[start - 1]["id"] != "43e61dd5" or cells[stop]["id"] != "cell-26":
        raise RuntimeError("Historical crossword cell boundary changed")
    cells[start:stop] = CELLS
    with NOTEBOOK.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(notebook, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
    print("Replaced the new section with six instruction/code pairs")


if __name__ == "__main__":
    main()
