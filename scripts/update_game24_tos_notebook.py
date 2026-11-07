"""Update only the Game24 ToS cells and notes after offline verification."""

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "notebooks/01_awwab_game24_crosswords.ipynb"
RESULTS = ROOT / "results/game24/tos_appendix_a_verification_2026_11_02"
PAPER = "https://arxiv.org/html/2404.11833v3"

BFS = '''from time import perf_counter

# Thought of Search, Appendix A: https://arxiv.org/html/2404.11833v3
# Only the paper's visible-space typesetting glyph was changed to " ".
def _str(state):
    if isinstance(state, dict):
        return str(state)
    return " ".join(sorted(list([str(s) for s in state])))

def reconstruct_plan(s, Closed):
    plan = []
    current = s
    while current is not None:
        plan.append(current)
        c = _str(current)
        current = Closed[c]
    return plan[::-1]

def bfs(state, successor_states, is_goal):
    expanded = 0
    generated = 0
    s = state
    Q = [tuple((s, None))]
    Closed = dict()
    while len(Q) > 0:
        # Get the top from the queue
        s, parent = Q[0][0], Q[0][1]
        del Q[0]
        c = _str(s)
        if c in Closed:
            continue
        Closed[c] = parent
        if is_goal(s):
            return reconstruct_plan(s, Closed), expanded, generated
        expanded += 1
        for t in successor_states(s):
            Q.append(tuple((t,s)))
            generated += 1
    return None, expanded, generated

# Existing notebook calls retain their names; these aliases do not change search.
game24_state_key = _str
game24_reconstruct_path = reconstruct_plan
game24_bfs = bfs
'''


def lines(value):
    return value.splitlines(keepends=True)


def markdown(text, ident):
    return {"cell_type": "markdown", "id": ident, "metadata": {}, "source": lines(text)}


def main():
    notebook = json.loads(PATH.read_text(encoding="utf-8"))
    generated_ids = {"game24-tos-protocol-20261102", "game24-tos-fresh-20261102", "game24-tos-published-results-20261102", "game24-tos-fresh-results-20261102", "game24-tos-final-20261102"}
    generated_ids.update(f"game24-tos-result-{family}-{attempt}-20261102" for family in ("fresh", "published") for attempt in range(1, 6))
    cells = [cell for cell in notebook["cells"] if cell["id"] not in generated_ids]
    by_id = {f"cell-{i}": cell for i, cell in enumerate(cells)}
    by_id["cell-14"]["source"] = lines(BFS)
    # The original output was produced with the earlier refactor.
    by_id["cell-14"]["execution_count"] = None
    by_id["cell-14"]["outputs"] = []
    preface = (
        "**Game24 ToS protocol.** We use the paper's Game24 prompts from Appendix B.1 and its BFS, state key, and path reconstruction from Appendix A. "
        "The BFS code below follows the paper's operation order; the visible-space glyph was transcribed as a normal space, and aliases keep existing notebook calls working. "
        "The five published-function replays below use the paper's GPT-4-generated functions. The later five fresh attempts reuse saved GPT-6-generated functions. "
        "Both use the 1,362 rows in `data/game24/24.csv`; IDs 901–1000 are the shared comparison subset. "
        "Search and post-search validation run locally without API calls. Historical generation cells do make Azure API calls and must not be rerun for this verification. "
        f"[Paper source]({PAPER})."
    )
    fresh = (
        "**Fresh GPT-6 ToS verification.** The saved successor requests reproduce the Appendix B.1 Game24 prompt exactly and start five separate conversations. "
        "Each saved goal request uses the paper's goal prompt and includes that attempt's earlier user message and actual successor reply. "
        "We reuse the saved function pairs on all 1,362 puzzles with the Appendix A BFS and report IDs 901–1000 separately. "
        "The generation cells below are historical paid Azure calls; the new offline verification makes no API calls."
    )
    inserts = {"cell-11": markdown(preface, "game24-tos-protocol-20261102"), "cell-46": markdown(fresh, "game24-tos-fresh-20261102")}
    result_file = RESULTS / "summary.csv"
    if result_file.exists():
        with result_file.open(newline="", encoding="utf-8") as handle:
            summary = list(csv.DictReader(handle))
        lookup = {(r["family"], int(r["attempt"]), r["subset"]): r for r in summary}
        # Refresh only Game24 ToS timing references in the consolidated table.
        overall = by_id["cell-158"]
        overall_text = "".join(overall["source"])
        for family, label in (("published", "Published Run"), ("fresh", "Fresh ToS")):
            for attempt in range(1, 6):
                for subset, condition in (("all1362", "full"), ("shared_901_1000", "shared")):
                    if family == "published" and condition == "shared":
                        continue
                    row = lookup[(family, attempt, subset)]
                    pattern = rf"(?m)^(\| Game24 \| {condition} \| {label} {attempt} \|[^\r\n]*\| )[^|\r\n]*(\|)$"
                    replacement = rf"\g<1>{float(row['search_seconds']):.2f} \g<2>"
                    overall_text, count = re.subn(pattern, replacement, overall_text)
                    assert count == 1, (family, attempt, condition)
        if "Game24 ToS accuracy and search times in this table use the corrected Appendix A verification" not in overall_text:
            overall_text = overall_text.replace(
                "This consolidated table is derived from the saved files linked below.",
                "Game24 ToS accuracy and search times in this table use the corrected Appendix A verification in `results/game24/tos_appendix_a_verification_2026_11_02/`; its saved functions and historical files were reused without API calls. Other methods retain their historical results.\n\nThis consolidated table is derived from the saved files linked below.",
                1,
            )
        overall["source"] = lines(overall_text)
        shared_note = by_id["cell-105"]
        shared_text = "".join(shared_note["source"])
        shared_text = shared_text.replace(
            "This cell reads saved files only; it makes no API requests or solver reruns.",
            "This cell reads the historical saved files only; it makes no API requests or solver reruns. The corrected Appendix A verification separately confirms 100/100 validated solutions for each fresh ToS attempt on these IDs, with no status or state-count changes.",
            1,
        )
        shared_note["source"] = lines(shared_text)
        def note(family):
            rows = [r for r in summary if r["family"] == family and r["subset"] == "all1362"]
            shared = [r for r in summary if r["family"] == family and r["subset"] == "shared_901_1000"]
            label = "Published-function replay" if family == "published" else "Fresh GPT-6 ToS"
            parts = [f"**{label}, corrected Appendix A BFS.** Saved functions were reused; no new API calls were made."]
            for row, subset in zip(rows, shared):
                parts.append(
                    f"Run {row['attempt']}: {row['validated_solutions']}/1,362 exact validated solutions "
                    f"({subset['validated_solutions']}/100 on IDs 901–1000); "
                    f"{row['no_goal_found']} no-goal, {row['validation_failed']} validation failures, {row['errors']} errors; "
                    f"{float(row['search_seconds']):.3f} s search time, excluding expression reconstruction and independent validation. "
                    f"Historical validated: {row['historical_validated_solutions']}/1,362; changed statuses: {row['changed_statuses']}; "
                    f"changed expanded/generated counts: {row['changed_expanded_counts']}/{row['changed_generated_counts']}."
                )
            if family == "published":
                parts.append("Published functions remain unchanged. Runs with exact float equality can miss fractional solutions, including [3, 3, 8, 8].")
            else:
                parts.append("These are five separate saved GPT-6 implementations, not five new generations or five distinct puzzle sets.")
            return "\n\n".join(parts)
        inserts["cell-45"] = markdown(note("published"), "game24-tos-published-results-20261102")
        inserts["cell-76"] = markdown(note("fresh"), "game24-tos-fresh-results-20261102")
        result_slots = {}
        for family, slots in (("published", (44, 23, 27, 33, 37)), ("fresh", (52, 59, 64, 69, 74))):
            for attempt, index in enumerate(slots, 1):
                row = next(r for r in summary if r["family"] == family and r["attempt"] == str(attempt) and r["subset"] == "all1362")
                shared_row = next(r for r in summary if r["family"] == family and r["attempt"] == str(attempt) and r["subset"] == "shared_901_1000")
                result_slots[f"cell-{index}"] = markdown(
                    f"**Corrected local result, run {attempt}.** {row['validated_solutions']}/1,362 independently validated solutions; {shared_row['validated_solutions']}/100 on IDs 901–1000. "
                    f"No goal: {row['no_goal_found']}; validation failures: {row['validation_failed']}; errors: {row['errors']}. "
                    f"BFS search took {float(row['search_seconds']):.3f} s, excluding expression reconstruction and exact validation. "
                    f"The historical run had {row['historical_validated_solutions']}/1,362 validated solutions; {row['changed_statuses']} statuses changed. "
                    "The saved functions were reused; no new API calls were made.",
                    f"game24-tos-result-{family}-{attempt}-20261102",
                )
        final = (
            "### Game24 ToS reproduction note\n\n"
            f"The published BFS, state key and path reconstruction come from [Appendix A]({PAPER}); the successor and goal prompts come from Appendix B.1. "
            "The published-function replay uses the paper's five GPT-4 function variants. Fresh ToS uses five recorded GPT-6 function pairs, which may choose Fraction arithmetic, duplicate removal or different goal tolerances. "
            "The Azure Chat Completions generation used deployment `gpt-6-luna-2`, API version `2024-12-01-preview`, and a recorded 4,096 maximum completion tokens; temperature was left at the API default. "
            "The paper does not report a temperature or token cap, so matching these settings cannot be claimed. "
            "All five executable fresh function pairs matched their saved model responses and reviewed function files at the function-body level; no substantive edits were found. "
            "Offline checks covered repeated numbers, zero divisors, fractional solutions, input mutation and an unsolvable example. "
            "The exact-arithmetic expression validator runs after search and does not guide or change BFS. Search times exclude reconstruction and validation. "
            "All verification results are in `results/game24/tos_appendix_a_verification_2026_11_02/`; historical results remain available for comparison. "
            "Validated outcomes and expanded/generated state counts did not change; measured runtimes vary between executions."
        )
        inserts["cell-76-final"] = markdown(final, "game24-tos-final-20261102")
    updated = []
    for index, cell in enumerate(cells):
        slot = f"cell-{index}"
        if slot in ("cell-11", "cell-46"):
            updated.append(inserts[slot])
        updated.append(cell)
        if result_file.exists() and slot in result_slots:
            updated.append(result_slots[slot])
        if slot in ("cell-45", "cell-76") and slot in inserts:
            updated.append(inserts[slot])
        if slot == "cell-76" and "cell-76-final" in inserts:
            updated.append(inserts["cell-76-final"])
    notebook["cells"] = updated
    PATH.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
