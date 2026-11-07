def successors(state, horizontal_answers, vertical_answers):
    """Return successor 5x5 grids, each formed by filling one row or column."""
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        raise ValueError("state must be a 5x5 grid")

    # Keep only five-character candidates and remove duplicates.
    def clean(words):
        return list(dict.fromkeys(
            word.strip().lower()
            for word in words
            if isinstance(word, str) and len(word.strip()) == n
        ))

    across = [clean(words) for words in horizontal_answers]
    down = [clean(words) for words in vertical_answers]

    if len(across) != n or len(down) != n:
        raise ValueError("There must be five horizontal and five vertical clue lists")

    # Work on a normalized copy; do not modify the input state.
    grid = []
    for row in state:
        new_row = []
        for cell in row:
            if cell is None:
                new_row.append(None)
            elif isinstance(cell, str) and len(cell) == 1:
                new_row.append(cell.lower())
            else:
                raise ValueError("Each cell must be None or a single character")
        grid.append(new_row)

    # Collect compatible candidates for every row and column.
    slots = []
    for kind, pools in (("row", across), ("col", down)):
        for i, words in enumerate(pools):
            cells = grid[i] if kind == "row" else [grid[r][i] for r in range(n)]
            compatible = [
                word for word in words
                if all(cell is None or cell == letter
                       for cell, letter in zip(cells, word))
            ]

            # An impossible line means this state cannot be extended.
            if not compatible:
                return []

            blanks = sum(cell is None for cell in cells)
            if blanks:
                slots.append((len(compatible), kind, i, compatible))

    # No unfinished lines: this is a complete state.
    if not slots:
        return []

    # Minimum remaining values: branch on the most constrained line.
    _, kind, i, compatible = min(slots, key=lambda slot: slot[0])

    result = []
    seen = set()

    for word in compatible:
        next_grid = [row[:] for row in grid]

        if kind == "row":
            next_grid[i] = list(word)
        else:
            for r, letter in enumerate(word):
                next_grid[r][i] = letter

        key = tuple(tuple(row) for row in next_grid)
        if key not in seen:
            seen.add(key)
            result.append(next_grid)

    return result
