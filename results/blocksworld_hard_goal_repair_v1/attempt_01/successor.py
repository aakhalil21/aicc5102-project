def successor_states(state):
    successors = []

    predicates = set(state)
    arm_empty = "arm-empty" in predicates

    if arm_empty:
        # Pick up a clear block from the table.
        for predicate in predicates:
            parts = predicate.split(" ", 1)
            if len(parts) == 2 and parts[0] == "on-table":
                block = parts[1]
                if f"clear {block}" in predicates:
                    successor = predicates.copy()
                    successor.remove(f"on-table {block}")
                    successor.remove(f"clear {block}")
                    successor.remove("arm-empty")
                    successor.add(f"holding {block}")
                    successors.append(successor)

        # Unstack a clear block from the block beneath it.
        for predicate in predicates:
            parts = predicate.split(" ", 2)
            if len(parts) == 3 and parts[0] == "on":
                block, support = parts[1], parts[2]
                if f"clear {block}" in predicates:
                    successor = predicates.copy()
                    successor.remove(f"on {block} {support}")
                    successor.remove(f"clear {block}")
                    successor.remove("arm-empty")
                    successor.add(f"holding {block}")
                    successor.add(f"clear {support}")
                    successors.append(successor)

    # Put down a held block.
    for predicate in predicates:
        parts = predicate.split(" ", 1)
        if len(parts) == 2 and parts[0] == "holding":
            block = parts[1]
            successor = predicates.copy()
            successor.remove(f"holding {block}")
            successor.add(f"on-table {block}")
            successor.add(f"clear {block}")
            successor.add("arm-empty")
            successors.append(successor)

            # Stack the held block on a clear block.
            for clear_predicate in predicates:
                clear_parts = clear_predicate.split(" ", 1)
                if len(clear_parts) == 2 and clear_parts[0] == "clear":
                    support = clear_parts[1]
                    if support != block:
                        successor = predicates.copy()
                        successor.remove(f"holding {block}")
                        successor.remove(f"clear {support}")
                        successor.add(f"on {block} {support}")
                        successor.add(f"clear {block}")
                        successor.add("arm-empty")
                        successors.append(successor)

    return successors