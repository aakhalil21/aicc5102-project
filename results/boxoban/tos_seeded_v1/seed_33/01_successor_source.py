def successors(state, walls, targets, width, height):
    player, boxes = state
    box_set = set(boxes)
    row, col = divmod(player, width)
    moves = (
        ("U", -1, 0),
        ("D", 1, 0),
        ("L", 0, -1),
        ("R", 0, 1),
    )
    result = []

    for action, dr, dc in moves:
        next_row, next_col = row + dr, col + dc
        if not (0 <= next_row < height and 0 <= next_col < width):
            continue

        next_cell = next_row * width + next_col
        if next_cell in walls:
            continue

        if next_cell in box_set:
            beyond_row, beyond_col = next_row + dr, next_col + dc
            if not (0 <= beyond_row < height and 0 <= beyond_col < width):
                continue

            beyond_cell = beyond_row * width + beyond_col
            if beyond_cell in walls or beyond_cell in box_set:
                continue

            new_boxes = tuple(sorted((box_set - {next_cell}) | {beyond_cell}))
            result.append((action, (next_cell, new_boxes)))
        else:
            result.append((action, (next_cell, boxes)))

    return result
