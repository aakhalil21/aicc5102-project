"""Transcribe only Appendix A DFS and the initial B.2 user turns from arXiv v3 source.

Usage: python build_transcription.py /path/to/2404.11833v3-source.tar.gz
The source archive is available at https://export.arxiv.org/src/2404.11833v3.
This script never calls an API or executes generated model code.
"""

import hashlib
import json
import re
import sys
import tarfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
SOURCE_URL = "https://arxiv.org/html/2404.11833v3"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def extract(source_archive):
    archive_bytes = Path(source_archive).read_bytes()
    with tarfile.open(source_archive, "r:gz") as archive:
        tex_bytes = archive.extractfile("main.tex").read()
    lines = tex_bytes.decode("utf-8").splitlines()

    start = lines.index("\\section{Search implementation}")
    code_start = next(i for i in range(start, len(lines)) if lines[i] == "\\begin{minted}{python}")
    code_end = lines.index("\\end{minted}", code_start)
    appendix_code = "\n".join(lines[code_start + 1:code_end]) + "\n"
    dfs_code = appendix_code[:appendix_code.index("def bfs(")] + appendix_code[appendix_code.index("def dfs("):]
    # The only edit is removing the unrelated BFS function from Appendix A.
    # No token inside _str, reconstruct_plan, or dfs is changed.
    assert dfs_code.count("c = str(s)") == 1
    corrected_code = dfs_code.replace("c = _str(current)", "c = str(current)", 1)
    assert corrected_code != dfs_code

    b2 = lines.index("\\subsection{Mini crossword}")
    next_section = next(i for i in range(b2 + 1, len(lines)) if lines[i].startswith("\\subsection{"))
    run_starts = [i for i in range(b2, next_section) if re.fullmatch(r"\\subsubsection\{Experiment Run [1-5]\.\}", lines[i])]
    assert len(run_starts) == 5
    records = []
    for run, first in enumerate(run_starts, 1):
        last = run_starts[run] if run < 5 else next_section
        section = lines[first:last]
        first_user = section.index("{\\em User}:")
        first_assistant = section.index("{\\em ChatGPT}:")
        first_turn = section[first_user + 1:first_assistant]
        prose = first_turn[0]
        block_start = first_turn.index("\\begin{minted}{python}")
        block_end = first_turn.index("\\end{minted}")
        example = "\n".join(first_turn[block_start + 1:block_end])
        trailing = [x.strip() for x in first_turn[block_end + 1:] if x.strip() and not x.startswith("\\")]
        assert trailing == ([] if run == 1 else ["Note that some of the possible answers are not exactly 5 character long."])
        successor = prose + "\n\n" + example + ("\n\n" + trailing[0] if trailing else "")

        next_user = section.index("{\\em User}:", first_assistant + 1)
        next_assistant = section.index("{\\em ChatGPT}:", next_user + 1)
        goal_lines = [x.strip() for x in section[next_user + 1:next_assistant] if x.strip() and not x.startswith("\\")]
        assert len(goal_lines) == 1
        goal = goal_lines[0]
        records.append({
            "run": run,
            "successor_initial_user": successor,
            "goal_initial_user": goal,
            "successor_sha256": sha(successor.encode()),
            "goal_sha256": sha(goal.encode()),
            "example_candidate_lists_sha256": sha(example.encode()),
        })

    prompt_data = {
        "source": SOURCE_URL,
        "source_archive": "https://export.arxiv.org/src/2404.11833v3",
        "source_archive_sha256": sha(archive_bytes),
        "main_tex_sha256": sha(tex_bytes),
        "transcription": "Initial B.2 user prose and Python example only; LaTeX wrappers and typesetting-only blank lines removed. Code line order, indentation, candidate entries, and the run-specific trailing note are retained. Later feedback turns are not initial prompts.",
        "runs": records,
    }
    return dfs_code, corrected_code, prompt_data


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Pass the downloaded arXiv v3 source archive path.")
    published, corrected, prompts = extract(sys.argv[1])
    for name, content in (
        ("appendix_a_dfs_published.py", published),
        ("appendix_a_dfs_key_aligned.py", corrected),
        ("published_prompts.json", json.dumps(prompts, indent=2, ensure_ascii=False) + "\n"),
    ):
        with (HERE / name).open("w", encoding="utf-8", newline="") as handle:
            handle.write(content)
    print("Transcribed Appendix A DFS and five B.2 initial prompt pairs.")
    print("Published DFS SHA256:", sha(published.encode()))
    print("Key-aligned DFS SHA256:", sha(corrected.encode()))


if __name__ == "__main__":
    main()
