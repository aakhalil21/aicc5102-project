
def successor_states(current_state, rules):
    new_states = []
    for conditions, conclusion in rules:
        if isinstance(conditions, set):
            if conditions.issubset(current_state):
                new_state = current_state.union({conclusion})
                new_states.append(new_state)
        else:
            if conditions in current_state:
                new_state = current_state.union({conclusion})
                new_states.append(new_state)

    return new_states


def is_goal_state(state, target_fact):
    return target_fact in state
