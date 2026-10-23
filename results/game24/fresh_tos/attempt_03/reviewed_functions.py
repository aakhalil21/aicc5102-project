# Fresh ToS attempt 3
# Model-generated functions reviewed without corrections.

def successors(state):
    result = []

    for i in range(len(state)):
        for j in range(i + 1, len(state)):
            a, b = state[i], state[j]
            remaining = [x for k, x in enumerate(state) if k not in (i, j)]

            for value in (a + b, a * b, a - b, b - a):
                result.append(remaining + [value])

            if b != 0:
                result.append(remaining + [a / b])
            if a != 0:
                result.append(remaining + [b / a])

    return result

import math

def is_goal(state):
    return len(state) == 1 and math.isclose(state[0], 24)
