| Setting | Value |
|---|---|
| Deployment / model | - / - |
| API version | - |
| Problems | 100 (stratified by blocks, seed 2026) from 850 |
| Runs per method | 5 |
| Reasoning effort supported | None |
| cot: max_completion_tokens / reasoning_effort | 32768 / default |
| tos: max_completion_tokens / reasoning_effort | 16384 / default |
| rap_policy: max_completion_tokens / reasoning_effort | 4096 / low |
| rap_world: max_completion_tokens / reasoning_effort | 4096 / low |
| ToS search limits | BFS {'max_states': 300000, 'max_seconds': 30}, GBFS {'max_states': 500000, 'max_seconds': 20} |
| RAP | {'iters': 10, 'depth_slack': 4, 'depth_cap': 60, 'd': 3, 'w': 1.0, 'r1_weight': 0.5, 'goal_bonus': 100.0, 'early_stop': True, 'workers': 3, 'max_seconds': 1200} |
| CoT few-shot examples | ['synthetic, blocks u v w x y z, 4 actions', 'synthetic, blocks u v w x y z, 8 actions', 'synthetic, blocks u v w x y, 12 actions', 'synthetic, blocks u v w x y z, 16 actions'] |
| Logged runs in run_settings.jsonl | 9 |