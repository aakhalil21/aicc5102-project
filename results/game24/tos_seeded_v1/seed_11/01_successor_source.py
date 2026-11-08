from fractions import Fraction

def successors(state):
    numbers = [Fraction(n) for n in state]
    result = []

    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            a, b = numbers[i], numbers[j]
            remaining = [n for k, n in enumerate(numbers) if k not in (i, j)]

            outcomes = [a + b, a - b, b - a, a * b]
            if b != 0:
                outcomes.append(a / b)
            if a != 0:
                outcomes.append(b / a)

            for value in outcomes:
                result.append(remaining + [value])

    return result
