def is_goal(state, horizontal_answers, vertical_answers):
    """Return True if the grid is complete and every row/column is a listed answer."""
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        return False

    # Every cell must be filled.
    if any(cell is None for row in state for cell in row):
        return False

    # Normalize answer lists to lowercase, keeping only five-letter answers.
    def clean(words):
        return {
            word.lower()
            for word in words
            if isinstance(word, str) and len(word) == n
        }

    across = [clean(words) for words in horizontal_answers]
    down = [clean(words) for words in vertical_answers]

    # Each row must match an allowed horizontal answer.
    for r in range(n):
        row_word = "".join(str(cell).lower() for cell in state[r])
        if row_word not in across[r]:
            return False

    # Each column must match an allowed vertical answer.
    for c in range(n):
        column_word = "".join(str(state[r][c]).lower() for r in range(n))
        if column_word not in down[c]:
            return False

    return True
