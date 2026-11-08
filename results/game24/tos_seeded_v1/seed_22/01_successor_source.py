from fractions import Fraction

def successors(state):
    nums = [Fraction(x) for x in state]
    result = []

    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            a, b = nums[i], nums[j]
            remaining = [x for k, x in enumerate(nums) if k != i and k != j]
            outcomes = [a + b, a * b, a - b, b - a]

            if b != 0:
                outcomes.append(a / b)
            if a != 0:
                outcomes.append(b / a)

            for value in outcomes:
                result.append(remaining + [value])

    return result
