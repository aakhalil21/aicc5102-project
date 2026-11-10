"""Independent Sokoban rules, validation, and bounded conventional BFS."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from time import perf_counter

ACTIONS = ("U", "D", "L", "R")
DELTAS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}


@dataclass(frozen=True)
class Board:
    width: int
    height: int
    walls: frozenset[int]
    targets: frozenset[int]
    initial: tuple[int, tuple[int, ...]]


def from_rows(rows: list[str]) -> Board:
    if not rows or len({len(r) for r in rows}) != 1:
        raise ValueError("Board rows have inconsistent dimensions")
    h,w=len(rows),len(rows[0]);walls=set();targets=set();boxes=set();players=[]
    for r,line in enumerate(rows):
        for c,symbol in enumerate(line):
            index=r*w+c
            if symbol not in "# @$.*+": raise ValueError(f"Unsupported symbol {symbol!r}")
            if symbol=="#":walls.add(index)
            if symbol in ".*+":targets.add(index)
            if symbol in "$*":boxes.add(index)
            if symbol in "@+":players.append(index)
    if len(players)!=1 or len(boxes)!=len(targets): raise ValueError("Malformed player/box/target counts")
    return Board(w,h,frozenset(walls),frozenset(targets),(players[0],tuple(sorted(boxes))))


def neighbor(position:int,action:str,width:int,height:int):
    dr,dc=DELTAS[action];r,c=divmod(position,width);r+=dr;c+=dc
    return r*width+c if 0<=r<height and 0<=c<width else None


def step(board:Board,state,action:str):
    if action not in DELTAS: return None
    player,boxes=state;boxset=set(boxes)
    nxt=neighbor(player,action,board.width,board.height)
    if nxt is None or nxt in board.walls:return None
    if nxt in boxset:
        after=neighbor(nxt,action,board.width,board.height)
        if after is None or after in board.walls or after in boxset:return None
        boxset.remove(nxt);boxset.add(after)
    return nxt,tuple(sorted(boxset))


def reference_successors(state,walls,targets,width,height):
    board=Board(width,height,frozenset(walls),frozenset(targets),state)
    return [(action,child) for action in ACTIONS if (child:=step(board,state,action)) is not None]


def reference_goal(state,targets):
    return set(state[1])==set(targets)


def replay(board:Board,actions:list[str]):
    state=board.initial
    for action in actions:
        state=step(board,state,action)
        if state is None:return False,None
    return reference_goal(state,board.targets),state


def normalize_transitions(transitions,board:Board,state):
    if not isinstance(transitions,(list,tuple)):
        raise TypeError("Successors must return a list/tuple")
    out=[]
    for pair in transitions:
        if not isinstance(pair,(list,tuple)) or len(pair)!=2:raise TypeError("Successor item must be (action,state)")
        action,child=pair
        if not isinstance(action,str) or action not in ACTIONS:raise TypeError("Invalid action")
        if not isinstance(child,(list,tuple)) or len(child)!=2:raise TypeError("Invalid state")
        player,boxes=child
        if not isinstance(player,int) or not isinstance(boxes,(list,tuple,set,frozenset)):
            raise TypeError("Invalid player/boxes")
        boxes=tuple(sorted(boxes))
        if len(boxes)!=len(state[1]) or len(set(boxes))!=len(boxes):raise ValueError("Box count changed")
        if player in board.walls or player in boxes or any(b in board.walls or b<0 or b>=board.width*board.height for b in boxes):
            raise ValueError("Successor occupies invalid cell")
        out.append((action,(player,boxes)))
    return out


def bfs(board:Board,successors,goal,deadline_seconds=30.0,state_limit=100_000):
    """FIFO BFS, visited on discovery, one player action per edge, U/D/L/R order."""
    start=perf_counter();initial=board.initial
    queue=deque([initial]);parents={initial:(None,None)}
    expanded=generated=0
    while queue:
        if perf_counter()-start>deadline_seconds:
            return {"status":"TIME_LIMIT","expanded":expanded,"generated":generated,"discovered":len(parents)}
        state=queue.popleft();expanded+=1
        if goal(state,board.targets):
            actions=[];current=state
            while parents[current][0] is not None:
                previous,action=parents[current];actions.append(action);current=previous
            actions.reverse()
            return {"status":"GOAL_FOUND","actions":actions,"expanded":expanded,"generated":generated,"discovered":len(parents)}
        raw=successors(state,board.walls,board.targets,board.width,board.height)
        transitions=normalize_transitions(raw,board,state)
        generated+=len(transitions)
        # Fixed action order, preserving within-action order if a faulty
        # component emits duplicate or inconsistent transitions.
        for action,child in sorted(transitions,key=lambda x:ACTIONS.index(x[0])):
            if child in parents:continue
            if len(parents)>=state_limit:
                return {"status":"STATE_LIMIT","expanded":expanded,"generated":generated,"discovered":len(parents)}
            parents[child]=(state,action)
            queue.append(child)
    return {"status":"SEARCH_EXHAUSTED","expanded":expanded,"generated":generated,"discovered":len(parents)}
