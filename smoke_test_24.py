import itertools
from collections import deque
from time import perf_counter

# Source: Katz et al., Thought of Search (NeurIPS 2024), Listing 1.
# Published successor and goal functions; formatting normalised.
def generate_successor_states(state):
    successors = []
    n = len(state)

    for i, j in itertools.combinations(range(n), 2):
        a, b = state[i], state[j]
        remaining = [state[k] for k in range(n) if k != i and k != j]

        successors.append(remaining + [a + b])
        successors.append(remaining + [a * b])

        if a > b:
            successors.append(remaining + [a - b])
        else:
            successors.append(remaining + [b - a])

        if b != 0:
            successors.append(remaining + [a / b])
        if a != 0:
            successors.append(remaining + [b / a])

    return successors


def is_goal_state(state):
    return len(state) == 1 and state[0] == 24


# Project test runner: BFS with duplicate detection.
def solve(initial):
    queue = deque([(initial, [initial])])
    seen = {tuple(sorted(initial))}

    while queue:
        state, path = queue.popleft()

        if is_goal_state(state):
            return path

        for successor in generate_successor_states(state):
            key = tuple(sorted(successor))
            if key not in seen:
                seen.add(key)
                queue.append((successor, path + [successor]))

    return None


initial = [1, 2, 3, 4]
start = perf_counter()
path = solve(initial)
elapsed = perf_counter() - start

# Independently check the expected arithmetic for this one test case.
expected_path = [[1, 2, 3, 4], [3, 4, 3], [4, 6], [24]]
assert path == expected_path, f"Unexpected path: {path}"
assert ((1 + 2) + 3) * 4 == 24

print("Method: ToS published components + project BFS runner")
print("Input:", initial)
print("Path:", path)
print("Verified expression: ((1 + 2) + 3) * 4 = 24")
print("Result: PASS")
print(f"Search runtime: {elapsed:.6f} seconds")