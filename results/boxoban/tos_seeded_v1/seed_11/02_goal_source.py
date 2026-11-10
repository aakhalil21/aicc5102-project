def is_goal(state, targets):
    _, boxes = state
    return all(box in targets for box in boxes)
