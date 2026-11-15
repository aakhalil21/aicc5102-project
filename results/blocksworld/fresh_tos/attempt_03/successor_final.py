def successor_states(state):
    successors = []

    if "arm-empty" in state:
        for fact in state:
            parts = fact.split()

            if len(parts) == 2 and parts[0] == "on-table":
                block = parts[1]
                if f"clear {block}" in state:
                    successor = set(state)
                    successor.remove(f"on-table {block}")
                    successor.remove(f"clear {block}")
                    successor.remove("arm-empty")
                    successor.add(f"holding {block}")
                    successors.append(successor)

            elif len(parts) == 3 and parts[0] == "on":
                block, support = parts[1], parts[2]
                if f"clear {block}" in state:
                    successor = set(state)
                    successor.remove(f"on {block} {support}")
                    successor.remove(f"clear {block}")
                    successor.remove("arm-empty")
                    successor.add(f"holding {block}")
                    successor.add(f"clear {support}")
                    successors.append(successor)

    for fact in state:
        parts = fact.split()
        if len(parts) == 2 and parts[0] == "holding":
            block = parts[1]

            successor = set(state)
            successor.remove(f"holding {block}")
            successor.add(f"on-table {block}")
            successor.add(f"clear {block}")
            successor.add("arm-empty")
            successors.append(successor)

            for target_fact in state:
                target_parts = target_fact.split()
                if len(target_parts) == 2 and target_parts[0] == "clear":
                    target = target_parts[1]
                    successor = set(state)
                    successor.remove(f"holding {block}")
                    successor.remove(f"clear {target}")
                    successor.add(f"on {block} {target}")
                    successor.add(f"clear {block}")
                    successor.add("arm-empty")
                    successors.append(successor)

    return successors