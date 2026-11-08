def successors(state, horizontal_answers, vertical_answers):
    """
    Return successor 5x5 grids.

    Each successor fills one currently unfinished row or column with a
    compatible answer. Cells are None or single-character strings.
    Answers and grid letters are compared case-insensitively; placed
    letters are uppercase.
    """
    n = 5
    grid = [
        [None if cell is None else str(cell).upper() for cell in row]
        for row in state
    ]

    if len(grid) != n or any(len(row) != n for row in grid):
        raise ValueError("state must be a 5x5 grid")

    def clean(words):
        # Ignore answers that do not fit a 5-letter slot; remove duplicates.
        return list(dict.fromkeys(
            str(word).upper()
            for word in words
            if len(str(word)) == n
        ))

    across = [clean(words) for words in horizontal_answers]
    down = [clean(words) for words in vertical_answers]

    if len(across) != n or len(down) != n:
        raise ValueError("There must be five horizontal and five vertical clue lists")

    def matching(words, cells):
        return [
            word for word in words
            if all(cell is None or cell == word[i]
                   for i, cell in enumerate(cells))
        ]

    def line_cells(kind, index, board):
        if kind == "row":
            return board[index][:]
        return [board[r][index] for r in range(n)]

    def line_words(kind, index):
        return across[index] if kind == "row" else down[index]

    def board_is_consistent(board):
        # Every row and column must still match at least one clue answer.
        for kind in ("row", "col"):
            for i in range(n):
                if not matching(line_words(kind, i), line_cells(kind, i, board)):
                    return False
        return True

    if not board_is_consistent(grid):
        return []

    # Choose the unfinished line with the fewest compatible answers (MRV).
    choices = []
    for kind in ("row", "col"):
        for i in range(n):
            cells = line_cells(kind, i, grid)
            if any(cell is None for cell in cells):
                options = matching(line_words(kind, i), cells)
                if not options:
                    return []
                choices.append((len(options), kind, i, options))

    if not choices:  # The grid is complete.
        return []

    _, kind, index, options = min(choices, key=lambda item: item[0])

    result = []
    seen = set()

    for word in options:
        next_grid = [row[:] for row in grid]

        for offset, letter in enumerate(word):
            if kind == "row":
                next_grid[index][offset] = letter
            else:
                next_grid[offset][index] = letter

        if board_is_consistent(next_grid):
            key = tuple(tuple(row) for row in next_grid)
            if key not in seen:
                seen.add(key)
                result.append(next_grid)

    return result
