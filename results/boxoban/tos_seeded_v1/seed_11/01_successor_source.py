def successors(state, walls, targets, width, height):
    player, boxes = state
    box_set = set(boxes)
    row, col = divmod(player, width)
    result = []

    for action, dr, dc in (("U", -1, 0), ("D", 1, 0), ("L", 0, -1), ("R", 0, 1)):
        next_row, next_col = row + dr, col + dc
        if not (0 <= next_row < height and 0 <= next_col < width):
            continue

        next_cell = next_row * width + next_col
        if next_cell in walls:
            continue

        if next_cell in box_set:
            box_row, box_col = next_row + dr, next_col + dc
            if not (0 <= box_row < height and 0 <= box_col < width):
                continue

            box_destination = box_row * width + box_col
            if box_destination in walls or box_destination in box_set:
                continue

            new_boxes = tuple(sorted((box_set - {next_cell}) | {box_destination}))
        else:
            new_boxes = boxes

        result.append((action, (next_cell, new_boxes)))

    return result
