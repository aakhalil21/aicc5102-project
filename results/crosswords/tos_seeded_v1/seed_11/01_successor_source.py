def successor(state, horizontal_answers, vertical_answers):
    """Return all valid states reachable by filling one row or column.

    `state` is a 5x5 list of lists containing letters or None.
    """
    size = 5

    if len(state) != size or any(len(row) != size for row in state):
        raise ValueError("state must be a 5x5 grid")

    def valid_words(words):
        return [
            word.lower()
            for word in words
            if isinstance(word, str) and len(word) == size
        ]

    rows = [valid_words(words) for words in horizontal_answers]
    cols = [valid_words(words) for words in vertical_answers]

    def matches(line, word):
        return all(cell is None or cell == letter
                   for cell, letter in zip(line, word))

    def has_candidate(line, words):
        return any(matches(line, word) for word in words)

    def grid_is_viable(grid):
        # Every row and column must still match at least one answer.
        for r in range(size):
            if not has_candidate(grid[r], rows[r]):
                return False

        for c in range(size):
            column = [grid[r][c] for r in range(size)]
            if not has_candidate(column, cols[c]):
                return False

        return True

    if not grid_is_viable(state):
        return []

    successors = {}

    def add_if_viable(child):
        if child != state and grid_is_viable(child):
            key = tuple(tuple(row) for row in child)
            successors[key] = child

    # Try placing an answer in each row.
    for r in range(size):
        for word in rows[r]:
            if matches(state[r], word):
                child = [row[:] for row in state]
                child[r] = list(word)
                add_if_viable(child)

    # Try placing an answer in each column.
    for c in range(size):
        column = [state[r][c] for r in range(size)]
        for word in cols[c]:
            if matches(column, word):
                child = [row[:] for row in state]
                for r, letter in enumerate(word):
                    child[r][c] = letter
                add_if_viable(child)

    return list(successors.values())
