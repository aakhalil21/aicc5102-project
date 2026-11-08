def successors(state):
    result = []

    for i in range(len(state)):
        for j in range(i + 1, len(state)):
            a, b = state[i], state[j]
            remaining = [x for k, x in enumerate(state) if k not in (i, j)]

            values = [a + b, a * b, a - b, b - a]
            if b != 0:
                values.append(a / b)
            if a != 0:
                values.append(b / a)

            for value in values:
                result.append(remaining + [value])

    return result
