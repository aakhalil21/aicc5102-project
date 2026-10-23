# Fresh ToS attempt 4
# Model-generated functions reviewed without corrections.

from fractions import Fraction

def successors(state):
    result = []

    for i in range(len(state)):
        for j in range(i + 1, len(state)):
            a, b = Fraction(state[i]), Fraction(state[j])
            remaining = [x for k, x in enumerate(state) if k != i and k != j]

            values = [a + b, a - b, b - a, a * b]
            if b != 0:
                values.append(a / b)
            if a != 0:
                values.append(b / a)

            for value in values:
                result.append(remaining + [value])

    return result

def is_goal(state):
    return len(state) == 1 and state[0] == 24
