def successors(state):
    result = []

    if "arm-empty" in state:
        # Pick up a clear block from the table.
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
                    result.append(new_state)

        # Unstack a clear block from the block beneath it.
        for predicate in state:
            parts = predicate.split()
            if len(parts) == 3 and parts[0] == "on":
                block, support = parts[1], parts[2]
                if f"clear {block}" in state:
                    new_state = set(state)
                    new_state.remove(f"on {block} {support}")
                    new_state.remove(f"clear {block}")
                    new_state.remove("arm-empty")
                    new_state.add(f"clear {support}")
                    new_state.add(f"holding {block}")
                    result.append(new_state)

    # Put down the block being held.
    for predicate in state:
        parts = predicate.split()
        if len(parts) == 2 and parts[0] == "holding":
            block = parts[1]

            new_state = set(state)
            new_state.remove(f"holding {block}")
            new_state.add(f"clear {block}")
            new_state.add(f"on-table {block}")
            new_state.add("arm-empty")
            result.append(new_state)

            # Stack the held block on a clear block.
            for clear_predicate in state:
                clear_parts = clear_predicate.split()
                if len(clear_parts) == 2 and clear_parts[0] == "clear":
                    support = clear_parts[1]
                    if support != block:
                        new_state = set(state)
                        new_state.remove(f"holding {block}")
                        new_state.remove(f"clear {support}")
                        new_state.add(f"on {block} {support}")
                        new_state.add(f"clear {block}")
                        new_state.add("arm-empty")
                        result.append(new_state)

    return result