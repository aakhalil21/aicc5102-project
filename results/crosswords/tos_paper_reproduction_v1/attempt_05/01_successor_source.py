def successors(state, horizontal_answers, vertical_answers):
    """Return all valid one-line successor states for a 5x5 crossword."""

    def valid_words(answers):
        # Normalize words and remove duplicates while preserving order.
        return list(dict.fromkeys(
            word.strip().lower()
            for answer_list in answers
            for word in answer_list
            if len(word.strip()) == 5
        ))

    horizontal = valid_words(horizontal_answers)
    vertical = valid_words(vertical_answers)

    if len(state) != 5 or any(len(row) != 5 for row in state):
        raise ValueError("state must be a 5x5 grid")

    def cell_matches(cell, letter):
        return cell is None or (
            isinstance(cell, str) and cell.lower() == letter
        )

    def word_matches(word, line):
        return all(cell_matches(cell, word[i])
                   for i, cell in enumerate(line))

    def grid_is_consistent(grid):
        # Every row and column must still match at least one candidate.
        for r in range(5):
            if not any(word_matches(w, grid[r]) for w in horizontal):
                return False

        for c in range(5):
            column = [grid[r][c] for r in range(5)]
            if not any(word_matches(w, column) for w in vertical):
                return False

        return True

    if not grid_is_consistent(state):
        return []

    results = []
    seen = set()

    # Try filling each incomplete row.
    for r in range(5):
        if all(cell is not None for cell in state[r]):
            continue

        for word in horizontal:
            if not word_matches(word, state[r]):
                continue

            grid = [row[:] for row in state]
            grid[r] = list(word)

            if grid_is_consistent(grid):
                key = tuple(tuple(row) for row in grid)
                if key not in seen:
                    seen.add(key)
                    results.append(grid)

    # Try filling each incomplete column.
    for c in range(5):
        column = [state[r][c] for r in range(5)]
        if all(cell is not None for cell in column):
            continue

        for word in vertical:
            if not word_matches(word, column):
                continue

            grid = [row[:] for row in state]
            for r, letter in enumerate(word):
                grid[r][c] = letter

            if grid_is_consistent(grid):
                key = tuple(tuple(row) for row in grid)
                if key not in seen:
                    seen.add(key)
                    results.append(grid)

    return results
