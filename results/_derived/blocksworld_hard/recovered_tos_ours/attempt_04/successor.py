def successors(state):
    result = []

    arm_empty = "arm-empty" in state
    clear_blocks = {
        p.split(maxsplit=1)[1]
        for p in state
        if p.startswith("clear ")
    }
    table_blocks = {
        p.split(maxsplit=1)[1]
        for p in state
        if p.startswith("on-table ")
    }
    held_blocks = {
        p.split(maxsplit=1)[1]
        for p in state
        if p.startswith("holding ")
    }
    on_relations = [
        p.split()[1:]
        for p in state
        if p.startswith("on ")
    ]

    if arm_empty:
        for block in table_blocks & clear_blocks:
            new_state = set(state)
            new_state.remove(f"clear {block}")
            new_state.remove(f"on-table {block}")
            new_state.remove("arm-empty")
            new_state.add(f"holding {block}")
            result.append(new_state)

        for block, support in on_relations:
            if block in clear_blocks:
                new_state = set(state)
                new_state.remove(f"clear {block}")
                new_state.remove(f"on {block} {support}")
                new_state.remove("arm-empty")
                new_state.add(f"clear {support}")
                new_state.add(f"holding {block}")
                result.append(new_state)

    for block in held_blocks:
        new_state = set(state)
        new_state.remove(f"holding {block}")
        new_state.add(f"clear {block}")
        new_state.add(f"on-table {block}")
        new_state.add("arm-empty")
        result.append(new_state)

        for support in clear_blocks:
            if support != block:
                new_state = set(state)
                new_state.remove(f"holding {block}")
                new_state.remove(f"clear {support}")
                new_state.add("arm-empty")
                new_state.add(f"clear {block}")
                new_state.add(f"on {block} {support}")
                result.append(new_state)

    return result