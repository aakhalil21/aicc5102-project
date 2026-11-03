
def successor_states(state, rules):
    successors = []

    for precondition, consequence in rules:
        if precondition in state and consequence not in state:
            new_state = set(state)
            new_state.add(consequence)
            successors.append(new_state)

    return successors


def is_goal_state(state, target_fact):
    return target_fact in state
