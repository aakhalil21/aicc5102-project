def successors(state):
    result = []

    predicates = [p.split() for p in state]

    clear = {p[1] for p in predicates if p[0] == "clear"}
    on_table = {p[1] for p in predicates if p[0] == "on-table"}
    holding = {p[1] for p in predicates if p[0] == "holding"}
    on = {(p[1], p[2]) for p in predicates if p[0] == "on"}
    arm_empty = "arm-empty" in state

    if arm_empty:
        for block in clear & on_table:
            successor = set(state)
            successor.remove(f"clear {block}")
            successor.remove(f"on-table {block}")
            successor.remove("arm-empty")
            successor.add(f"holding {block}")
            result.append(successor)

        for block, support in on:
            if block in clear:
                successor = set(state)
                successor.remove(f"clear {block}")
                successor.remove(f"on {block} {support}")
                successor.remove("arm-empty")
                successor.add(f"holding {block}")
                successor.add(f"clear {support}")
                result.append(successor)

    for block in holding:
        successor = set(state)
        successor.remove(f"holding {block}")
        successor.add(f"clear {block}")
        successor.add(f"on-table {block}")
        successor.add("arm-empty")
        result.append(successor)

        for support in clear:
            if support != block:
                successor = set(state)
                successor.remove(f"holding {block}")
                successor.remove(f"clear {support}")
                successor.add(f"on {block} {support}")
                successor.add(f"clear {block}")
                successor.add("arm-empty")
                result.append(successor)

    return result