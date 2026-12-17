def successor_states(state):
    successors = []
    seen = set()

    def add_successor(new_state):
        key = frozenset(new_state)
        if key not in seen:
            seen.add(key)
            successors.append(new_state)

    if "arm-empty" in state:
        for predicate in state:
            parts = predicate.split()
            if len(parts) == 2 and parts[0] == "on-table":
                block = parts[1]
                if f"clear {block}" in state:
                    new_state = set(state)
                    new_state.remove(f"on-table {block}")
                    new_state.remove(f"clear {block}")
                    new_state.remove("arm-empty")
                    new_state.add(f"holding {block}")
                    add_successor(new_state)

            elif len(parts) == 3 and parts[0] == "on":
                block, support = parts[1], parts[2]
                if block != support and f"clear {block}" in state:
                    new_state = set(state)
                    new_state.remove(f"on {block} {support}")
                    new_state.remove(f"clear {block}")
                    new_state.remove("arm-empty")
                    new_state.add(f"holding {block}")
                    if not any(
                        p.startswith("on ") and len(p.split()) == 3
                        and p.split()[2] == support
                        for p in new_state
                    ):
                        new_state.add(f"clear {support}")
                    add_successor(new_state)

    for predicate in state:
        parts = predicate.split()
        if len(parts) == 2 and parts[0] == "holding":
            block = parts[1]

            new_state = set(state)
            new_state.remove(f"holding {block}")
            new_state.add(f"on-table {block}")
            new_state.add(f"clear {block}")
            new_state.add("arm-empty")
            add_successor(new_state)

            for target_predicate in state:
                target_parts = target_predicate.split()
                if (
                    len(target_parts) == 2
                    and target_parts[0] == "clear"
                    and target_parts[1] != block
                ):
                    target = target_parts[1]
                    new_state = set(state)
                    new_state.remove(f"holding {block}")
                    new_state.remove(f"clear {target}")
                    new_state.add(f"on {block} {target}")
                    new_state.add(f"clear {block}")
                    new_state.add("arm-empty")
                    add_successor(new_state)

    return successors