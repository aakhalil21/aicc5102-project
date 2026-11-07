def _str(state):
    if isinstance(state, dict):
        return str(state)
    return " ".join(sorted(list([str(s) for s in state])))


def reconstruct_plan(s, Closed):
    plan = []
    current = s
    while current is not None:
        plan.append(current)
        c = _str(current)
        current = Closed[c]
    return plan[::-1]
    

def dfs(state, successor_states, is_goal):
    expanded = 0
    generated = 0
    s = state
    Q = [tuple((s, None))]
    Closed = dict()
    while len(Q) > 0:
        # Get the top from the queue
        s, parent = Q[-1][0], Q[-1][1]
        del Q[-1]
        c = str(s)
        if c in Closed:
            continue
        Closed[c] = parent
        if is_goal(s):
            return reconstruct_plan(s, Closed), expanded, generated
        expanded += 1
        for t in successor_states(s):
            Q.append(tuple((t,s)))
            generated += 1
    return None, expanded, generated
