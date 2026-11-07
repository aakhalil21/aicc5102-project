def goal_test(state, horizontal_answers, vertical_answers):
    """Return True if state is a complete grid matching all row and column clues."""
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        return False

    def clean(words):
        return {
            word.strip().lower()
            for word in words
            if isinstance(word, str) and len(word.strip()) == n
        }

    if len(horizontal_answers) != n or len(vertical_answers) != n:
        return False

    # A goal state must contain a character in every cell.
    if any(
        not isinstance(cell, str) or len(cell) != 1
        for row in state
        for cell in row
    ):
        return False

    rows = [clean(words) for words in horizontal_answers]
    columns = [clean(words) for words in vertical_answers]

    # Check every row and column against its answer candidates.
    for r in range(n):
        word = "".join(state[r]).lower()
        if word not in rows[r]:
            return False

    for c in range(n):
        word = "".join(state[r][c] for r in range(n)).lower()
        if word not in columns[c]:
            return False

    return True
