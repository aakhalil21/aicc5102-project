def heuristic(state, goal_state):
    current_support = {}
    children = {}

    for fact in state:
        parts = fact.split()
        if len(parts) == 3 and parts[0] == "on":
            block, support = parts[1], parts[2]
            current_support[block] = support
            children.setdefault(support, []).append(block)
        elif len(parts) == 2 and parts[0] == "on-table":
            current_support[parts[1]] = None

    goals = []
    for fact in goal_state:
        parts = fact.split()
        if len(parts) == 3 and parts[0] == "on":
            goals.append((parts[1], parts[2]))

    misplaced = [(block, support) for block, support in goals
                 if current_support.get(block) != support]

    blockers = set()
    for block, support in misplaced:
        for endpoint in (block, support):
            stack = list(children.get(endpoint, ()))
            while stack:
                above = stack.pop()
                if above not in blockers:
                    blockers.add(above)
                    stack.extend(children.get(above, ()))

    return 2 * len(misplaced) + 2 * len(blockers)