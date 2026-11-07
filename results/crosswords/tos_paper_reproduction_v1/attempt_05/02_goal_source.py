def is_goal(state, horizontal_answers, vertical_answers):
    """Return True if state is a complete grid matching all row and column clues."""

    if len(state) != 5 or any(len(row) != 5 for row in state):
        return False

    # A completed crossword contains one letter in every cell.
    if any(
        not isinstance(cell, str) or len(cell) != 1
        for row in state
        for cell in row
    ):
        return False

    def valid_candidates(candidates):
        return {
            word.strip().lower()
            for word in candidates
            if isinstance(word, str) and len(word.strip()) == 5
        }

    # Each row must match one of that row's candidate answers.
    for r in range(5):
        row_word = "".join(state[r]).lower()
        if row_word not in valid_candidates(horizontal_answers[r]):
            return False

    # Each column must match one of that column's candidate answers.
    for c in range(5):
        column_word = "".join(state[r][c] for r in range(5)).lower()
        if column_word not in valid_candidates(vertical_answers[c]):
            return False

    return True
