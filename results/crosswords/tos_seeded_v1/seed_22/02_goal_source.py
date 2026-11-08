def is_goal(state, horizontal_answers, vertical_answers):
    """Return True if the grid is full and every row and column is a valid answer."""
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        return False

    if any(cell is None for row in state for cell in row):
        return False

    def normalize(word):
        return str(word).upper()

    # Build the completed row and column words.
    rows = ["".join(normalize(cell) for cell in row) for row in state]
    columns = [
        "".join(normalize(state[r][c]) for r in range(n))
        for c in range(n)
    ]

    return (
        all(word in {normalize(answer) for answer in answers}
            for word, answers in zip(rows, horizontal_answers))
        and
        all(word in {normalize(answer) for answer in answers}
            for word, answers in zip(columns, vertical_answers))
    )
