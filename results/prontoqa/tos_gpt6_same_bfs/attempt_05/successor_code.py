def generate_successors(state, rules):
    successors = []
    seen = set()

    for entity, property_ in state:
        for rule in rules:
            if rule["if"] == property_:
                conclusion = (entity, rule["then"])
                if conclusion not in state:
                    successor = frozenset((*state, conclusion))
                    if successor not in seen:
                        seen.add(successor)
                        successors.append(successor)

    return successors