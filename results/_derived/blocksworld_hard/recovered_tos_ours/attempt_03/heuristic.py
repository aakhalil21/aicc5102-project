def heuristic(state, goal_state):
    on = {}
    children = {}
    held = set()
    on_table = set()
    clear = set()

    for predicate in state:
        parts = predicate.split()
        if parts[0] == "on" and len(parts) == 3:
            block, support = parts[1], parts[2]
            on[block] = support
            children.setdefault(support, set()).add(block)
        elif parts[0] == "holding" and len(parts) == 2:
            held.add(parts[1])
        elif parts[0] == "on-table" and len(parts) == 2:
            on_table.add(parts[1])
        elif parts[0] == "clear" and len(parts) == 2:
            clear.add(parts[1])

    def blocks_above(block):
        found = set()
        todo = list(children.get(block, ()))
        while todo:
            above = todo.pop()
            if above not in found:
                found.add(above)
                todo.extend(children.get(above, ()))
        return found

    score = 0
    blockers_to_move = set()

    for predicate in goal_state:
        parts = predicate.split()
        if parts[0] == "on" and len(parts) == 3:
            block, support = parts[1], parts[2]
            if on.get(block) != support:
                score += 1 if block in held else 2
                blockers_to_move.update(blocks_above(block))
                blockers_to_move.update(blocks_above(support))
        elif parts[0] == "on-table" and len(parts) == 2:
            block = parts[1]
            if block not in on_table:
                score += 1 if block in held else 2
                blockers_to_move.update(blocks_above(block))
        elif parts[0] == "clear" and len(parts) == 2:
            block = parts[1]
            if block not in clear:
                blockers_to_move.update(blocks_above(block))
        elif parts[0] == "arm-empty" and predicate not in state:
            score += 1
        elif parts[0] == "holding" and len(parts) == 2:
            if predicate not in state:
                score += 1

    return score + 2 * len(blockers_to_move)