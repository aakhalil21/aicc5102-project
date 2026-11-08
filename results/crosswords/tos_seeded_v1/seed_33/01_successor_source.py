def successor_states(state, horizontal_answers, vertical_answers):
    """
    Return all successor 5x5 states.

    Each successor fills one unfinished row or column with a compatible
    five-letter answer. Returns [] if the state is inconsistent or complete.
    """
    n = 5

    if len(state) != n or any(len(row) != n for row in state):
        raise ValueError("state must be a 5x5 array")
    if len(horizontal_answers) != n or len(vertical_answers) != n:
        raise ValueError("Provide five horizontal and five vertical answer lists")

    # Normalize to lowercase, discard answers that cannot fill a five-cell line,
    # and remove duplicates while preserving order.
    def clean(words):
        return list(dict.fromkeys(
            word.lower()
            for word in words
            if isinstance(word, str) and len(word) == n
        ))

    across = [clean(words) for words in horizontal_answers]
    down = [clean(words) for words in vertical_answers]

    def matching_answers(cells, words):
        return [
            word for word in words
            if all(cell is None or str(cell).lower() == letter
                   for cell, letter in zip(cells, word))
        ]

    # Gather viable candidates for each line.
    lines = []
    for r in range(n):
        cells = state[r]
        options = matching_answers(cells, across[r])
        if not options:
            return []
        if any(cell is None for cell in cells):
            lines.append(("row", r, options))

    for c in range(n):
        cells = [state[r][c] for r in range(n)]
        options = matching_answers(cells, down[c])
        if not options:
            return []
        if any(cell is None for cell in cells):
            lines.append(("column", c, options))

    if not lines:  # The grid is already complete.
        return []

    # Minimum-remaining-values heuristic: branch on the line with the fewest
    # compatible answers.
    kind, index, options = min(lines, key=lambda line: len(line[2]))

    successors = []
    seen = set()

    for word in options:
        child = [row[:] for row in state]

        if kind == "row":
            child[index] = list(word)
        else:
            for r, letter in enumerate(word):
                child[r][index] = letter

        # Forward-check: discard the child if any crossing line has no answer.
        consistent = True
        for r in range(n):
            if not matching_answers(child[r], across[r]):
                consistent = False
                break

        if consistent:
            for c in range(n):
                column = [child[r][c] for r in range(n)]
                if not matching_answers(column, down[c]):
                    consistent = False
                    break

        key = tuple(tuple(row) for row in child)
        if consistent and key not in seen:
            seen.add(key)
            successors.append(child)

    return successors
