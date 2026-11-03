
def successor_states(current_state, rules):
    new_states = set()

    for x, y in rules:
        if x in current_state:
            new_state = set(current_state)
            new_state.add(y)
            new_states.add(frozenset(new_state))

    return new_states


def is_goal_state(state, target_fact):
    return target_fact in state
