def heuristic(state, goal_state):
    state = set(state)
    goal_state = set(goal_state)

    on_facts = set()
    above = {}
    for fact in state:
        parts = fact.split()
        if len(parts) == 3 and parts[0] == "on":
            block, support = parts[1], parts[2]
            on_facts.add(fact)
            above.setdefault(support, set()).add(block)

    held = {
        fact.split(maxsplit=1)[1]
        for fact in state
        if fact.startswith("holding ")
    }

    def blocks_above(block):
        result = set()
        stack = list(above.get(block, ()))
        while stack:
            current = stack.pop()
            if current not in result:
                result.add(current)
                stack.extend(above.get(current, ()))
        return result

    movers = set()
    unsatisfied_goal_blocks = set()

    for fact in goal_state:
        parts = fact.split()
        if len(parts) == 3 and parts[0] == "on" and fact not in on_facts:
            block, support = parts[1], parts[2]
            unsatisfied_goal_blocks.add(block)
            movers.add(block)
            movers.update(blocks_above(block))
            movers.update(blocks_above(support))

    # Each moved block needs an action to lift and one to place; a held
    # block only needs its placement action.
    estimate = 2 * len(movers - held) + len(movers & held)

    # Include unmet non-relational goals, such as clear or arm-empty.
    for fact in goal_state:
        if fact not in state:
            parts = fact.split()
            if len(parts) == 2 and parts[0] == "clear":
                block = parts[1]
                estimate += len(blocks_above(block)) + (1 if block in held else 0)
            elif fact == "arm-empty":
                estimate += 1

    return estimate