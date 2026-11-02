def generate_successors(state, rules):
    successors = []
    seen = set()

    for entity, property_ in state:
        for rule in rules:
            if property_ == rule["if"]:
                conclusion = (entity, rule["then"])
                if conclusion not in state:
                    successor = state | {conclusion}
                    if successor not in seen:
                        seen.add(successor)
                        successors.append(successor)

    return successors