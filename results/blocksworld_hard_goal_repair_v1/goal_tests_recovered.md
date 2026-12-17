# Goal unit tests on the five recovered goal functions (no model calls)

Rule: subset check: every goal fact holds in the state (cell 12 goal_subset). Accept/reject cases: 20 problems (every 5th in block-count order, 4-20 blocks), final state and the state one action before the end of the rebuild's validated attempt 2 GBFS plan. Initial states: all 100 (goal holds in 0 of them).

| Attempt | Goal code | Accept (must be True) | Reject (must be False) | Initial (= subset) | Result |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | `return state == goal_state` | 0/20 | 20/20 | 100/100 | FAIL |
| 2 | `return set(goal_state).issubset(state)` | 20/20 | 20/20 | 100/100 | pass |
| 3 | `return goal_state.issubset(state)` | 20/20 | 20/20 | 100/100 | pass |
| 4 | `return goal_state.issubset(state)` | 20/20 | 20/20 | 100/100 | pass |
| 5 | `return state == goal_state` | 0/20 | 20/20 | 100/100 | FAIL |

First failure message per failing attempt:

- attempt_01: is_goal_state(state, goal_state) returned False for the state {'arm-empty', 'clear b', 'clear d', 'on a c', 'on d a', 'on-table b', 'on-table c'} with goal_state {'on a c', 'on d a'}, but the state contains every goal fact. The goal only lists some facts; other true facts may also be present.
- attempt_05: is_goal_state(state, goal_state) returned False for the state {'arm-empty', 'clear b', 'clear d', 'on a c', 'on d a', 'on-table b', 'on-table c'} with goal_state {'on a c', 'on d a'}, but the state contains every goal fact. The goal only lists some facts; other true facts may also be present.
