def is_goal(state, horizontal_answers, vertical_answers):
    """Return True if the 5x5 grid is complete and every row and column
    matches an allowed five-character answer.
    """
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        return False
    if len(horizontal_answers) != n or len(vertical_answers) != n:
        return False
    if any(cell is None for row in state for cell in row):
        return False

    def valid_words(candidates):
        return {
            word.strip().lower()
            for word in candidates
            if isinstance(word, str) and len(word.strip()) == n
        }

    # Check each completed row.
    for r in range(n):
        row_word = "".join(str(cell).lower() for cell in state[r])
        if row_word not in valid_words(horizontal_answers[r]):
            return False

    # Check each completed column.
    for c in range(n):
        column_word = "".join(str(state[r][c]).lower() for r in range(n))
        if column_word not in valid_words(vertical_answers[c]):
            return False

    return True
