def is_goal(state, horizontal_answers, vertical_answers):
    """Return True if state is a complete grid matching an allowed answer
    for every row and column.
    """
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        return False

    # A goal must contain one letter in every cell.
    if any(
        not isinstance(cell, str) or len(cell) != 1
        for row in state
        for cell in row
    ):
        return False

    grid = [[cell.lower() for cell in row] for row in state]

    def valid_words(words):
        return {
            word.strip().lower()
            for word in words
            if isinstance(word, str) and len(word.strip()) == n
        }

    # Each completed row must be one of its allowed horizontal answers.
    for r in range(n):
        row_word = "".join(grid[r])
        if row_word not in valid_words(horizontal_answers[r]):
            return False

    # Each completed column must be one of its allowed vertical answers.
    for c in range(n):
        column_word = "".join(grid[r][c] for r in range(n))
        if column_word not in valid_words(vertical_answers[c]):
            return False

    return True
