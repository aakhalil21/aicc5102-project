def successors(state, horizontal_answers, vertical_answers):
    """Return successor grids formed by filling one row or column.

    A grid cell is either None or a single letter. Answers are matched
    case-insensitively; newly filled letters are lowercase.
    """
    n = 5
    if len(state) != n or any(len(row) != n for row in state):
        raise ValueError("state must be a 5x5 grid")

    grid = []
    for row in state:
        normalized_row = []
        for cell in row:
            if cell is None:
                normalized_row.append(None)
            elif isinstance(cell, str) and len(cell) == 1:
                normalized_row.append(cell.lower())
            else:
                raise ValueError("each cell must be None or a single letter")
        grid.append(normalized_row)

    def valid_words(words):
        # Remove duplicates while preserving input order.
        return list(dict.fromkeys(
            word.strip().lower()
            for word in words
            if isinstance(word, str) and len(word.strip()) == n
        ))

    horizontal = [valid_words(words) for words in horizontal_answers]
    vertical = [valid_words(words) for words in vertical_answers]

    def matching(words, cells):
        return [
            word for word in words
            if all(cell is None or cell == letter
                   for cell, letter in zip(cells, word))
        ]

    # Collect the current pattern and compatible answers for every line.
    lines = []
    for r in range(n):
        lines.append(("h", r, grid[r], horizontal[r]))

    for c in range(n):
        cells = [grid[r][c] for r in range(n)]
        lines.append(("v", c, cells, vertical[c]))

    unfinished = []
    for direction, index, cells, words in lines:
        options = matching(words, cells)
        if not options:
            return []  # This state cannot lead to a solution.
        if any(cell is None for cell in cells):
            unfinished.append((len(options), direction, index, cells, options))

    if not unfinished:
        return []  # The grid is complete; it has no successors.

    # Choose the unfinished line with the fewest compatible answers.
    _, direction, index, cells, options = min(
        unfinished, key=lambda item: item[0]
    )

    result = []
    seen = set()

    for word in options:
        child = [row[:] for row in grid]

        if direction == "h":
            child[index] = list(word)
        else:
            for r, letter in enumerate(word):
                child[r][index] = letter

        # Prune if this placement makes any crossing line impossible.
        child_is_viable = True
        for line_direction, line_index, _, words in lines:
            if line_direction == "h":
                child_cells = child[line_index]
            else:
                child_cells = [child[r][line_index] for r in range(n)]

            if not matching(words, child_cells):
                child_is_viable = False
                break

        key = tuple(tuple(row) for row in child)
        if child_is_viable and key not in seen:
            seen.add(key)
            result.append(child)

    return result
