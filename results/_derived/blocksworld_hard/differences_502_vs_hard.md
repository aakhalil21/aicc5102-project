| Setting | 502 run | Hard set | Note |
|---|---|---|---|
| CoT `max_completion_tokens` | 16,384 | 32,768 | adapted: longer answers for up to 20 blocks |
| CoT 4-shot examples | synthetic, blocks f g h, 2 actions; synthetic, blocks f g h i, 4 actions; synthetic, blocks f g h i, 6 actions; synthetic, blocks f g h i, 8 actions | synthetic, blocks u v w x y z, 4 actions; synthetic, blocks u v w x y z, 8 actions; synthetic, blocks u v w x y, 12 actions; synthetic, blocks u v w x y z, 16 actions | adapted: new synthetic examples with blocks u-z (never in this dataset), 4/8/12/16 actions |
| RAP `reasoning_effort` | deployment default | low | adapted: cost |
| RAP `max_completion_tokens` | 16,384 | 4,096 | adapted: short JSON / ADD-DEL answers |
| RAP depth limit | 16 | best known + 4 (cap 60) | adapted: plans here reach about 60 actions |
| RAP time cap per problem | none | 1,200 s | adapted: many failures stop at this cap |
| ToS BFS limits (states / seconds) | 500,000 / 60 s | 300,000 / 30 s | lower limits; BFS fails above 8 blocks anyway |
| ToS GBFS (goal-count heuristic) | not used | 500,000 / 20 s | our extension, not in the paper |
| ToS-ours heuristic written by the LLM | not used | 3rd prompt + GBFS | our extension, not in the paper |
| Runs per method | 3 (CoT); RAP 1 complete + 1 partial; ToS-ours 3 attempts | 5 (CoT); RAP 2 complete + 1 partial; ToS-ours 5 attempts | partial runs are not counted as runs |

**Exact vs adapted on the hard set.** Only *ToS-paper BFS* (the paper's published functions with BFS) is close to the paper. Every other hard-set row is **adapted**: GBFS, the LLM heuristic, the new CoT examples and the RAP settings above. For ToS-paper, "5 runs" means the paper's 5 different published function pairs, not 5 repeats.