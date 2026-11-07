def goal_test(state, horizontal_answers, vertical_answers):
    """Return True if the grid is full and every row and column is an answer."""
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        return False

    if any(cell is None for row in state for cell in row):
        return False

    rows = ["".join(str(cell).lower() for cell in row) for row in state]
    cols = [
        "".join(str(state[r][c]).lower() for r in range(n))
        for c in range(n)
    ]

    def is_answer(word, answers):
        return any(
            isinstance(answer, str) and answer.lower() == word
            for answer in answers
        )

    return (
        all(is_answer(rows[r], horizontal_answers[r]) for r in range(n))
        and all(is_answer(cols[c], vertical_answers[c]) for c in range(n))
    )
