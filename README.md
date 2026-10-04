# Thought of Search: Reproduction and Comparison with ToT and CoT

This is our group project for **AICC5102 Principles of AI, Section 3, Fall 2026**. We are studying *Thought of Search* and plan to compare it with *Tree of Thoughts* and *Chain of Thought* on four problems.

The project is at an early stage. We have run an initial Game of 24 test and a batch of 20 dataset puzzles. The full experiments and method comparisons are still to be done.

## Research question

How do Thought of Search (ToS), Tree of Thoughts (ToT), and Chain of Thought (CoT) compare in producing correct solutions and using computing resources across four search problems?

## Main paper

Michael Katz, Harsha Kokel, Kavitha Srinivas, and Shirin Sohrabi. **Thought of Search: Planning with Language Models Through the Lens of Efficiency.** NeurIPS 2024.

- [Main paper](https://arxiv.org/abs/2404.11833)
- [Related AutoToS repository](https://github.com/IBM/AutoToS)
- [Tree of Thoughts paper](https://arxiv.org/abs/2305.10601)
- [Tree of Thoughts code and data](https://github.com/princeton-nlp/tree-of-thought-llm)

AutoToS extends the original method. We will identify any components we reuse from that repository separately from the original ToS setup.

## Methods and problems

We plan to compare:

- **ToS:** An LLM writes successor and goal-checking functions, which a search algorithm then uses to solve instances.
- **ToT:** An LLM proposes and evaluates alternative reasoning paths during search.
- **CoT:** An LLM is prompted to produce a step-by-step solution.

The four planned problems are Game of 24, Mini Crosswords, BlocksWorld, and PrOntoQA. We will compare methods on the same selected cases and document our own ToT adaptations where needed.

## What we have completed

Our current tests use the paper's published Game of 24 functions with a project BFS runner. **No LLM model or API was called during these runs.** They test the search stage using existing functions; they do not reproduce the LLM code-generation stage.

| Test | Result | Recorded search time |
| --- | --- | --- |
| Single input `[1, 2, 3, 4]` | PASS; verified expression `((1 + 2) + 3) * 4 = 24` | 0.000963 seconds |
| First 20 dataset rows | 20/20 numerical goals found | 0.011084 seconds total |

The batch result does not yet mean 100% independently validated accuracy. We still need to reconstruct and validate an expression for each answer, including checking that each input number is used exactly once. These results are initial execution evidence, not a full reproduction of the paper. Runtime will vary between computers and runs.

- Single-test evidence: commit [`71a8703`](https://github.com/aakhalil21/aicc5102-project/tree/71a8703).
- Dataset-test update: commit [`2a059ed`](https://github.com/aakhalil21/aicc5102-project/tree/2a059ed).

## Current files

| File | Purpose |
| --- | --- |
| `smoke_test_24.py` | Runs the initial Game of 24 test. |
| `smoke_test_24_output.txt` | Saved output from the initial test. |
| `test_24_dataset.py` | Runs the first 20 puzzles from the dataset. |
| `data/24.csv` | Game of 24 dataset with 1,362 puzzles. |
| `results/24_first20.csv` | Saved results from the 20-puzzle test. |

Dataset source: [Game of 24 CSV in the ToT repository](https://github.com/princeton-nlp/tree-of-thought-llm/blob/master/src/tot/data/24/24.csv). The dataset comes from the linked repository; we did not create it.

## Running the current tests

We ran the tests using **Windows, VS Code, PowerShell, and Python 3.12.10**. The commands below use the virtual environment directly, so activation is not needed.

### 1. Clone the project

Repository access is needed because the project is private.

```powershell
git clone https://github.com/aakhalil21/aicc5102-project.git
cd aicc5102-project
```

If you already cloned the project, open its folder in VS Code.

### 2. Create the virtual environment

Skip this command if `.venv` already exists.

```powershell
python -m venv .venv
```

### 3. Run the single-case test

```powershell
.\.venv\Scripts\python.exe smoke_test_24.py
```

The saved run returned `PASS` for `[1, 2, 3, 4]`.

### 4. Run the first 20 dataset puzzles

```powershell
.\.venv\Scripts\python.exe test_24_dataset.py
```

Run this from the project root. The dataset should be at `data/24.csv`, and the batch output is saved to `results/24_first20.csv`. Rerunning the script may replace that result file. The single-case output may also appear because the batch script imports the smoke-test module.

API access will be needed later if we use a hosted model for code generation, ToT, or CoT. We have not selected or tested the model for those experiments yet.

## Next steps

1. Add independent answer validation for Game of 24.
2. Run the larger Game of 24 evaluation and keep the results and code versions together.
3. Set up Mini Crosswords, BlocksWorld, and PrOntoQA using available data and the paper's descriptions.
4. Test LLM-generated ToS functions separately from the published functions.
5. Implement the ToT and CoT comparisons using shared cases, recorded models, and clear budgets.
6. Compare solution accuracy, invalid answers, timeouts, LLM calls, tokens, and runtime.

We will report ToS code-generation and debugging costs separately from search time. For random methods, we plan to use at least three seeds and report the mean and standard deviation. We aim for five ToS code-generation runs. Larger LLM experiments will depend on the available time and API budget.

## Proposed extension

The crossword setup provides ten candidate answers per clue, including the correct one. We propose testing what happens when selected correct answers are removed, and when fixed LLM-generated candidate lists are used without inserting the correct answers ourselves.

All methods will receive identical lists and select only from them. We will measure solution success and failure detection, since missing candidates can make the intended solution impossible. This is our proposed limitation study, not an experiment already completed or a new search algorithm. An additional problem is optional if time allows.

## Team roles

| Member | Student ID | Planned responsibility |
| --- | --- | --- |
| Awwab Khalil | 60105648 | ToS reproduction, data preparation, and validation code |
| Maryam Alsendi | 60322591 | ToT implementation and experiments |
| Haleema Sadia | 60328150 | CoT experiments, cost comparisons, and graphs |

We will all review the results and contribute to the report.

## AI use

We used ChatGPT Astra to help plan the comparison, revise the proposal and this README, and prepare the test scripts. We ran the tests and saved their outputs. We will check AI-assisted work and report further use as the project develops.
