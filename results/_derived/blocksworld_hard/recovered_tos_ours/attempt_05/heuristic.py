def heuristic(state, goal_state):
    support = {}
    held = None

    for fact in state:
        parts = fact.split()
        if len(parts) == 3 and parts[0] == "on":
            support[parts[1]] = parts[2]
        elif len(parts) == 2 and parts[0] == "holding":
            held = parts[1]

    # Find every block above each block in the current stacks.
    above = {}
    for block in support:
        current = support[block]
        seen = set()
        while current in support and current not in seen:
            seen.add(current)
            above.setdefault(current, set()).add(block)
            current = support[current]

    estimate = 0

    for fact in goal_state:
        parts = fact.split()
        if len(parts) != 3 or parts[0] != "on":
            continue

        block, target = parts[1], parts[2]
        if support.get(block) == target:
            continue

        # Moving the goal block onto its target takes at least two actions.
        estimate += 2

        # Blocks above either endpoint must be moved out of the way first.
        obstructing = (above.get(block, set()) | above.get(target, set()))
        obstructing.discard(block)
        estimate += 2 * len(obstructing)

    if held is not None:
        # A held block must be placed before another block can be picked up.
        estimate += 1

    return estimate