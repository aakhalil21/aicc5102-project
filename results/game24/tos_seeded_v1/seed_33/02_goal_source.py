def is_goal(state):
    return len(state) == 1 and abs(state[0] - 24) < 1e-9
