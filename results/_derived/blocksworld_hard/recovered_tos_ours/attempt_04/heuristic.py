def heuristic(state, goal_state):
    on = {}
    above = {}

    for fact in state:
        parts = fact.split()
        if len(parts) == 3 and parts[0] == "on":
            block, support = parts[1], parts[2]
            on[block] = support
            above.setdefault(support, []).append(block)

    score = sum(1 for fact in goal_state if fact not in state)
    blockers = set()

    for fact in goal_state:
        parts = fact.split()
        if len(parts) != 3 or parts[0] != "on" or fact in state:
            continue

        block, support = parts[1], parts[2]

        for base in (block, support):
            stack = list(above.get(base, ()))
            while stack:
                obstructing = stack.pop()
                if obstructing != block and obstructing not in blockers:
                    blockers.add(obstructing)
                    stack.extend(above.get(obstructing, ()))

    return max(0, score + len(blockers) * 2)