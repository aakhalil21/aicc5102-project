
def successor_states(current_state, rules):
    new_states = set()
    mutable_current_state = set(current_state)

    for condition, result in rules:
        if condition in mutable_current_state:
            new_state = mutable_current_state.copy()
            new_state.add(result)
            new_states.add(frozenset(new_state))

    return new_states


def is_goal_state(state, target_fact):
    return target_fact in state
