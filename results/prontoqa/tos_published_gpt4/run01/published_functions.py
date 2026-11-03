
def apply_rule(state, rule):
    """Apply a rule to the state if applicable."""
    if rule[0] in state:
        return state | {rule[1]}
    return state


def generate_successor_states(state, rules):
    """Generate all successor states by applying rules to the current state."""
    new_states = set()
    for rule in rules:
        new_state = apply_rule(state, rule)
        if new_state != state:  # Only add new states
            new_states.add(frozenset(new_state))
    return new_states


def is_goal_state(state, target_fact):
    """Check if the state contains the target fact."""
    return target_fact in state
