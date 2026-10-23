# Fresh ToS attempt 1
# Model-generated functions reviewed without corrections.

def successors(state):
    result = []
    seen = set()

    for i in range(len(state)):
        for j in range(i + 1, len(state)):
            a, b = state[i], state[j]
            remaining = [x for k, x in enumerate(state) if k not in (i, j)]

            values = [a + b, a - b, b - a, a * b]
            if b != 0:
                values.append(a / b)
            if a != 0:
                values.append(b / a)

            for value in values:
                next_state = remaining + [value]
                key = tuple(sorted(next_state))
                if key not in seen:
                    seen.add(key)
                    result.append(next_state)

    return result

def is_goal(state):
    return len(state) == 1 and abs(state[0] - 24) < 1e-9
