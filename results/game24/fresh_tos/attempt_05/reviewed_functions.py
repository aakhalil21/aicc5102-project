# Fresh ToS attempt 5
# Model-generated functions reviewed without corrections.

from fractions import Fraction

def successors(state):
    numbers = [Fraction(x) for x in state]
    result = []

    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            a, b = numbers[i], numbers[j]
            remaining = [x for k, x in enumerate(numbers) if k != i and k != j]

            values = [a + b, a - b, b - a, a * b]
            if b != 0:
                values.append(a / b)
            if a != 0:
                values.append(b / a)

            for value in values:
                successor = remaining + [value]
                if successor not in result:
                    result.append(successor)

    return result

def is_goal(state):
    return len(state) == 1 and state[0] == 24
