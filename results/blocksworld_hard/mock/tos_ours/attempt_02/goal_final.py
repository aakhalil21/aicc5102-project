def is_goal_state(state, goal_state):
    return set(goal_state) <= set(state)
