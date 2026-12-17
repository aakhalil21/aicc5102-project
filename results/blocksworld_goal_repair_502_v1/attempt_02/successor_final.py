def successor_states(state):
    successors = []

    # Pick up a block from the table.
    if "arm-empty" in state:
        for predicate in state:
            parts = predicate.split()
            if len(parts) == 2 and parts[0] == "on-table":
                block = parts[1]
                if f"clear {block}" in state:
                    successor = set(state)
                    successor.remove(f"on-table {block}")
                    successor.remove(f"clear {block}")
                    successor.remove("arm-empty")
                    successor.add(f"holding {block}")
                    successors.append(successor)

    # Unstack a block from another block.
    if "arm-empty" in state:
        for predicate in state:
            parts = predicate.split()
            if len(parts) == 3 and parts[0] == "on":
                block, support = parts[1], parts[2]
                if f"clear {block}" in state:
                    successor = set(state)
                    successor.remove(predicate)
                    successor.remove(f"clear {block}")
                    successor.remove("arm-empty")
                    successor.add(f"holding {block}")
                    successor.add(f"clear {support}")
                    successors.append(successor)

    # Put down a held block.
    for predicate in state:
        parts = predicate.split()
        if len(parts) == 2 and parts[0] == "holding":
            block = parts[1]
            successor = set(state)
            successor.remove(predicate)
            successor.add(f"on-table {block}")
            successor.add(f"clear {block}")
            successor.add("arm-empty")
            successors.append(successor)

    # Stack a held block onto a clear block.
    for predicate in state:
        parts = predicate.split()
        if len(parts) == 2 and parts[0] == "holding":
            block = parts[1]
            for clear_predicate in state:
                clear_parts = clear_predicate.split()
                if len(clear_parts) == 2 and clear_parts[0] == "clear":
                    support = clear_parts[1]
                    successor = set(state)
                    successor.remove(predicate)
                    successor.remove(clear_predicate)
                    successor.add(f"on {block} {support}")
                    successor.add(f"clear {block}")
                    successor.add("arm-empty")
                    successors.append(successor)

    return successors