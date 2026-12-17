def successor_states(state):
    clear = {p.split()[1] for p in state if p.startswith("clear ")}
    table = {p.split()[1] for p in state if p.startswith("on-table ")}
    held = [p.split()[1] for p in state if p.startswith("holding ")]
    on = [(p.split()[1], p.split()[2]) for p in state if p.startswith("on ")]
    out = []
    if "arm-empty" in state:
        for b in clear & table:
            s = set(state); s -= {f"clear {b}", f"on-table {b}", "arm-empty"}; s.add(f"holding {b}"); out.append(s)
        for t, u in on:
            if t in clear:
                s = set(state); s -= {f"on {t} {u}", f"clear {t}", "arm-empty"}; s |= {f"holding {t}", f"clear {u}"}; out.append(s)
    for h in held:
        s = set(state); s.discard(f"holding {h}"); s |= {"arm-empty", f"clear {h}", f"on-table {h}"}; out.append(s)
        for u in clear:
            if u != h:
                s = set(state); s -= {f"holding {h}", f"clear {u}"}; s |= {"arm-empty", f"clear {h}", f"on {h} {u}"}; out.append(s)
    return out
