def heuristic(state, goal_state):
    on = {}
    for p in state:
        w = p.split()
        if w[0] == "on": on[w[1]] = w[2]
        elif w[0] == "on-table": on[w[1]] = "table"
    goal_on = {}
    for p in goal_state:
        w = p.split()
        if w[0] == "on": goal_on[w[1]] = w[2]
    above = {v: k for k, v in goal_on.items()}
    memo = {}
    def placed(b):
        if b in memo: return memo[b]
        memo[b] = False
        if b not in on: return False
        s = on[b]
        ok = (s == goal_on[b]) if b in goal_on else True
        if ok and s != "table":
            ok = not (s in above and above[s] != b) and placed(s)
        memo[b] = ok
        return ok
    blocks = set(on) | {p.split()[1] for p in state if p.startswith("holding")}
    return sum(2 for b in blocks if not placed(b))
