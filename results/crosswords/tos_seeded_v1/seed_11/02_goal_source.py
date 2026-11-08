def is_goal(state, horizontal_answers, vertical_answers):
    """Return True if the grid is complete and every row/column is an answer."""
    size = 5

    if len(state) != size or any(len(row) != size for row in state):
        return False

    if any(cell is None for row in state for cell in row):
        return False

    def normalize(words):
        return {word.lower() for word in words
                if isinstance(word, str) and len(word) == size}

    # Check each completed row against that row's possible answers.
    for r in range(size):
        row_word = "".join(state[r]).lower()
        if row_word not in normalize(horizontal_answers[r]):
            return False

    # Check each completed column against that column's possible answers.
    for c in range(size):
        column_word = "".join(state[r][c] for r in range(size)).lower()
        if column_word not in normalize(vertical_answers[c]):
            return False

    return True
