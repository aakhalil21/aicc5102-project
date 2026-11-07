def successors(state, horizontal_answers, vertical_answers):
    """Return all valid states reachable by filling one row or column.

    state is a 5x5 list of lists containing lowercase letters or None.
    """
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        raise ValueError("state must be a 5x5 grid")

    def clean_answers(answer_lists):
        # Ignore malformed entries, such as answers that are not 5 letters.
        return [
            {word.lower() for word in answers
             if isinstance(word, str) and len(word) == n}
            for answers in answer_lists
        ]

    rows = clean_answers(horizontal_answers)
    cols = clean_answers(vertical_answers)

    if len(rows) != n or len(cols) != n:
        raise ValueError("There must be five horizontal and five vertical answer lists")

    def matches(pattern, word):
        return all(cell is None or cell.lower() == word[i]
                   for i, cell in enumerate(pattern))

    def has_support(grid):
        # Every row and column must still match at least one possible answer.
        for r in range(n):
            if not any(matches(grid[r], word) for word in rows[r]):
                return False

        for c in range(n):
            pattern = [grid[r][c] for r in range(n)]
            if not any(matches(pattern, word) for word in cols[c]):
                return False

        return True

    if not has_support(state):
        return []

    result = []
    seen = set()

    # Try filling each row with each compatible answer.
    for r in range(n):
        for word in rows[r]:
            if not matches(state[r], word):
                continue

            new_state = [row[:] for row in state]
            new_state[r] = list(word)

            if has_support(new_state):
                key = tuple(tuple(row) for row in new_state)
                if key not in seen:
                    seen.add(key)
                    result.append(new_state)

    # Try filling each column with each compatible answer.
    for c in range(n):
        pattern = [state[r][c] for r in range(n)]

        for word in cols[c]:
            if not matches(pattern, word):
                continue

            new_state = [row[:] for row in state]
            for r in range(n):
                new_state[r][c] = word[r]

            if has_support(new_state):
                key = tuple(tuple(row) for row in new_state)
                if key not in seen:
                    seen.add(key)
                    result.append(new_state)

    return result
