def successors(state):
    result = []

    for predicate in state:
        if predicate.startswith("on-table "):
            block = predicate[len("on-table "):]
            if f"clear {block}" in state and "arm-empty" in state:
                new_state = set(state)
                new_state.remove(f"on-table {block}")
                new_state.remove(f"clear {block}")
                new_state.remove("arm-empty")
                new_state.add(f"holding {block}")
                result.append(new_state)

        elif predicate.startswith("on "):
            parts = predicate.split(maxsplit=2)
            if len(parts) == 3:
                block, support = parts[1], parts[2]
                if f"clear {block}" in state and "arm-empty" in state:
                    new_state = set(state)
                    new_state.remove(predicate)
                    new_state.remove(f"clear {block}")
                    new_state.remove("arm-empty")
                    new_state.add(f"holding {block}")
                    new_state.add(f"clear {support}")
                    result.append(new_state)

    for predicate in state:
        if predicate.startswith("holding "):
            block = predicate[len("holding "):]

            new_state = set(state)
            new_state.remove(predicate)
            new_state.update({f"on-table {block}", f"clear {block}", "arm-empty"})
            result.append(new_state)

            for clear_predicate in state:
                if clear_predicate.startswith("clear "):
                    support = clear_predicate[len("clear "):]
                    new_state = set(state)
                    new_state.remove(predicate)
                    new_state.remove(clear_predicate)
                    new_state.update({f"on {block} {support}", f"clear {block}", "arm-empty"})
                    result.append(new_state)

    return result