def successors(state, horizontal_answers, vertical_answers):
    """Return valid states formed by filling one incomplete row or column."""

    if (
        len(state) != 5
        or any(len(row) != 5 for row in state)
        or len(horizontal_answers) != 5
        or len(vertical_answers) != 5
    ):
        raise ValueError("state and clue lists must each have size 5")

    def candidates(words):
        # Keep only five-letter strings; normalize case and remove duplicates.
        return list(dict.fromkeys(
            word.strip().lower()
            for word in words
            if isinstance(word, str) and len(word.strip()) == 5
        ))

    # Keep each line's candidate list separate: row r uses horizontal[r],
    # and column c uses vertical[c].
    rows = [candidates(horizontal_answers[r]) for r in range(5)]
    columns = [candidates(vertical_answers[c]) for c in range(5)]

    def matches(word, line):
        return all(
            cell is None or (
                isinstance(cell, str)
                and len(cell) == 1
                and cell.lower() == word[i]
            )
            for i, cell in enumerate(line)
        )

    def is_consistent(grid):
        for r in range(5):
            if not any(matches(word, grid[r]) for word in rows[r]):
                return False

        for c in range(5):
            line = [grid[r][c] for r in range(5)]
            if not any(matches(word, line) for word in columns[c]):
                return False

        return True

    if not is_consistent(state):
        return []

    results = []
    seen = set()

    # Fill an incomplete row using only that row's candidates.
    for r in range(5):
        if all(cell is not None for cell in state[r]):
            continue

        for word in rows[r]:
            if not matches(word, state[r]):
                continue

            grid = [row[:] for row in state]
            grid[r] = list(word)

            if is_consistent(grid):
                key = tuple(tuple(row) for row in grid)
                if key not in seen:
                    seen.add(key)
                    results.append(grid)

    # Fill an incomplete column using only that column's candidates.
    for c in range(5):
        line = [state[r][c] for r in range(5)]
        if all(cell is not None for cell in line):
            continue

        for word in columns[c]:
            if not matches(word, line):
                continue

            grid = [row[:] for row in state]
            for r, letter in enumerate(word):
                grid[r][c] = letter

            if is_consistent(grid):
                key = tuple(tuple(row) for row in grid)
                if key not in seen:
                    seen.add(key)
                    results.append(grid)

    return results
