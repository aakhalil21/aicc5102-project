def successors(state, horizontal_answers, vertical_answers):
    """
    Return successor grids after filling one row or column.

    state: 5x5 list of lists containing letters or None.
    horizontal_answers[r]: candidate answers for row r.
    vertical_answers[c]: candidate answers for column c.
    """
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        raise ValueError("state must be a 5x5 grid")
    if len(horizontal_answers) != n or len(vertical_answers) != n:
        raise ValueError("There must be five sets of answers in each direction")

    grid = [list(row) for row in state]

    def valid_words(candidates):
        # Do not pad or truncate answers of the wrong length.
        return sorted({
            word.strip().lower()
            for word in candidates
            if isinstance(word, str) and len(word.strip()) == n
        })

    def matches(cells, word):
        return all(
            cell is None or str(cell).lower() == letter
            for cell, letter in zip(cells, word)
        )

    choices = []

    # Collect compatible candidates for every row.
    for r in range(n):
        cells = grid[r]
        candidates = [
            word for word in valid_words(horizontal_answers[r])
            if matches(cells, word)
        ]

        if all(cell is not None for cell in cells):
            if not candidates:
                return []  # This completed row cannot be a valid answer.
        else:
            if not candidates:
                return []  # No answer can fit this unfinished row.
            choices.append((len(candidates), "H", r, candidates))

    # Collect compatible candidates for every column.
    for c in range(n):
        cells = [grid[r][c] for r in range(n)]
        candidates = [
            word for word in valid_words(vertical_answers[c])
            if matches(cells, word)
        ]

        if all(cell is not None for cell in cells):
            if not candidates:
                return []
        else:
            if not candidates:
                return []
            choices.append((len(candidates), "V", c, candidates))

    if not choices:
        return []  # The grid is complete and valid.

    # Fill the most constrained unfinished line first.
    _, direction, index, candidates = min(choices, key=lambda item: item[0])

    result = []
    seen = set()

    for word in candidates:
        new_grid = [row[:] for row in grid]

        if direction == "H":
            new_grid[index] = list(word)
        else:
            for r, letter in enumerate(word):
                new_grid[r][index] = letter

        key = tuple(tuple(row) for row in new_grid)
        if key not in seen:
            seen.add(key)
            result.append(new_grid)

    return result
