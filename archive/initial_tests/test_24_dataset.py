import csv
from collections import deque
from pathlib import Path
from time import perf_counter

from smoke_test_24 import generate_successor_states, is_goal_state

# Importing smoke_test_24 also prints the previous smoke-test result.
# The dataset test starts below.

ROOT = Path(__file__).resolve().parent
LIMIT = 20


def bfs(initial):
    queue = deque([initial])
    seen = {tuple(sorted(initial))}
    expanded = 0

    while queue:
        state = queue.popleft()

        if is_goal_state(state):
            return state, expanded

        expanded += 1

        for successor in generate_successor_states(state):
            key = tuple(sorted(successor))

            if key not in seen:
                seen.add(key)
                queue.append(successor)

    return None, expanded


with (ROOT / "data" / "game24" / "24.csv").open(
    encoding="utf-8-sig", newline=""
) as file:
    puzzles = list(csv.DictReader(file))

results = []

print("\n--- Dataset test: published functions + BFS ---")

for row in puzzles[:LIMIT]:
    numbers = [int(value) for value in row["Puzzles"].split()]

    start = perf_counter()
    goal, expanded = bfs(numbers)
    elapsed = perf_counter() - start

    status = "GOAL_FOUND" if goal is not None else "SEARCH_EXHAUSTED"

    results.append({
        "rank": row["Rank"],
        "puzzle": row["Puzzles"],
        "status": status,
        "search_seconds": elapsed,
        "expanded_states": expanded,
    })

    print(
        f"Rank {row['Rank']}: {numbers} | "
        f"{status} | {elapsed:.6f} seconds"
    )

output_dir = ROOT / "results"
output_dir.mkdir(exist_ok=True)
output_file = output_dir / "24_first20.csv"

with output_file.open("w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=results[0].keys())
    writer.writeheader()
    writer.writerows(results)

found = sum(row["status"] == "GOAL_FOUND" for row in results)
total_time = sum(row["search_seconds"] for row in results)

print(f"\nGoals found: {found}/{len(results)}")
print(f"Total search time: {total_time:.6f} seconds")
print(f"Results saved to: {output_file}")