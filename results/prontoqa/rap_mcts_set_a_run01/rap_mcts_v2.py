# Frozen RAP-MCTS v2 definitions
import json
import math
from pathlib import Path
from time import perf_counter
from dataclasses import dataclass, field

# Requires client, config, RAP_SETTINGS, and check_cot_proof.

def rap_problem_context(item, problem):
    numbered_rules = "\n".join(
        f'{i}: {rule["source"]}\n'
        f'   Formal: {rule["if"]} -> {rule["then"]}'
        for i, rule in enumerate(problem["rules"])
    )

    initial_facts = "\n".join(
        f'{fact["entity"]}: {fact["property"]}'
        for fact in problem["facts"]
    )

    return f"""Initial facts:
{initial_facts}

Numbered rules:
{numbered_rules}

Query:
{item["query"]}

The formal predicates are the authoritative representation.
Preserve their exact spelling, including singular/plural forms.
Treat "prime" and "prime number" as distinct predicates.
Treat "real" and "real number" as distinct predicates.
Use only the supplied facts and rules.
"""

def make_rap_action_prompt(item, problem, state):
    return f"""{rap_problem_context(item, problem)}

Current fact:
{state["entity"]}: {state["property"]}

Select up to {RAP_SETTINGS["candidate_actions"]} different rules
whose formal premise exactly matches the current predicate:
{state["property"]}

Use exact string matching of predicates.
Do not treat singular and plural forms as interchangeable.
Do not apply the rules yet.
Return an empty list if no formal premise matches.

Return JSON only:
{{"rule_ids": [0, 1]}}
The numbers above illustrate the output format only.
"""

def make_rap_transition_prompt(item, problem, state, rule_id):
    rule = problem["rules"][rule_id]

    return f"""{rap_problem_context(item, problem)}

Current fact:
{state["entity"]}: {state["property"]}

Selected rule ID: {rule_id}
Original rule: {rule["source"]}

Formal premise: {rule["if"]}
Formal conclusion: {rule["then"]}

Apply this selected rule exactly once.

Instructions:
- The current predicate must exactly match the formal premise.
- If it matches, set applicable=true.
- Preserve the entity exactly.
- Copy the formal conclusion verbatim into next_fact.property.
- Do not pluralize, shorten, paraphrase, or add words.
- If it does not match, set applicable=false and next_fact=null.

Return JSON only, with this structure:
{{
  "applicable": true,
  "next_fact": {{
    "entity": "unchanged entity",
    "property": "verbatim formal conclusion"
  }}
}}
"""

def make_rap_evaluation_prompt(problem, state, rule_id, next_fact):
    rule = problem["rules"][rule_id]

    return f"""Evaluate one proposed logical inference using only
the current fact and the selected rule.

Current fact:
{state["entity"]}: {state["property"]}

Selected rule:
{rule["source"]}

Formal rule:
{rule["if"]} -> {rule["then"]}

Proposed next fact:
{next_fact["entity"]}: {next_fact["property"]}

A correct step must:
- Match the rule's premise exactly.
- Preserve the entity.
- Produce the rule's exact conclusion.
- Apply only this one rule.
- Use no outside knowledge.

Treat predicate names as distinct:
"prime" differs from "prime number".
"real" differs from "real number".

Assign a score between 0 and 1 indicating your confidence
that this single inference follows correctly from the supplied
fact and rule.

Scoring guidance:
- 0: clearly invalid.
- 0.5: uncertain.
- 1: clearly valid.

Judge only the correctness of this step, not whether it
answers the final query.

Return JSON only:
{{
  "score": 0.0,
  "explanation": "A brief justification."
}}
The score above illustrates the output format only.
"""

def rap_saved_json_request(folder, name, prompt):
    """Send or reuse one request and return its JSON output."""
    request_path = folder / f"{name}_request.json"
    response_path = folder / f"{name}_response.json"
    marker_path = folder / f"{name}_started.json"

    request = {
        "model": config["AZURE_OPENAI_DEPLOYMENT"],
        "messages": [{"role": "user", "content": prompt}],
        "max_completion_tokens": 2048,
    }

    if request_path.exists():
        saved_request = json.loads(
            request_path.read_text(encoding="utf-8")
        )
        if saved_request != request:
            raise RuntimeError(
                f"{name}: settings changed. Use a new test folder."
            )
    else:
        request_path.write_text(
            json.dumps(request, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    if response_path.exists():
        record = json.loads(
            response_path.read_text(encoding="utf-8")
        )
        source = "saved"
    else:
        if marker_path.exists():
            raise RuntimeError(
                f"{name}: an earlier request has no saved response. "
                "Review it before retrying."
            )

        marker_path.write_text(
            '{"status": "started"}', encoding="utf-8"
        )

        started = perf_counter()
        response = client.with_options(
            max_retries=0, timeout=240,
        ).chat.completions.create(**request)

        record = {
            "request_seconds": perf_counter() - started,
            "response": response.model_dump(mode="json"),
        }

        response_path.write_text(
            json.dumps(record, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        source = "new"

    full_response = record["response"]
    choices = full_response.get("choices") or []

    if not choices:
        raise ValueError(f"{name}: no choices returned.")

    choice = choices[0]
    content = (choice.get("message") or {}).get("content") or ""

    if choice.get("finish_reason") != "stop" or not content.strip():
        raise ValueError(f"{name}: empty or incomplete response.")

    output = json.loads(content)
    if not isinstance(output, dict):
        raise ValueError(f"{name}: expected a JSON object.")

    print(f"{name}: {source}")
    print(
        "Total tokens:",
        (full_response.get("usage") or {}).get("total_tokens"),
    )

    return output

@dataclass
class RAPNode:
    fact: dict
    parent: object = None
    rule_id: object = None
    reward: float = 0.0
    children: list = field(default_factory=list)
    expanded: bool = False
    visits: int = 0
    value: float = 0.0
    node_id: int = 0

def run_rap_mcts(item, problem, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    settings_path = folder / "search_settings.json"
    search_settings = {
        "settings": RAP_SETTINGS,
        "question_id": problem["id"],
        "reward": "model_generated_score_0_to_1",
        "selection": "UCT",
        "backup": "maximum_mean_future_reward",
        "final_selection": "highest_mean_reward_completed_trace",
    }

    if settings_path.exists():
        saved = json.loads(settings_path.read_text(encoding="utf-8"))
        if saved != search_settings:
            raise RuntimeError("Search settings changed. Use a new folder.")
    else:
        settings_path.write_text(
            json.dumps(search_settings, indent=2),
            encoding="utf-8",
        )

    if len(problem["facts"]) != 1:
        raise ValueError(
            "This initial implementation expects one starting fact."
        )

    target = problem["query"]
    opposite_property = (
        target["property"][4:]
        if target["property"].startswith("not ")
        else "not " + target["property"]
    )

    nodes = []
    completed = []
    request_records = {}

    def new_node(fact, parent=None, rule_id=None, reward=0.0):
        node = RAPNode(
            fact=dict(fact),
            parent=parent,
            rule_id=rule_id,
            reward=reward,
            node_id=len(nodes),
        )
        nodes.append(node)
        return node

    root = new_node(problem["facts"][0])

    def terminal_answer(node):
        if node.fact["entity"] != target["entity"]:
            return None
        if node.fact["property"] == target["property"]:
            return "TRUE"
        if node.fact["property"] == opposite_property:
            return "FALSE"
        return None

    def path_to(node):
        path = []
        while node is not None:
            path.append(node)
            node = node.parent
        return list(reversed(path))

    def depth(node):
        return len(path_to(node)) - 1

    def repeated_fact(node):
        ancestor = node.parent
        while ancestor is not None:
            if ancestor.fact == node.fact:
                return True
            ancestor = ancestor.parent
        return False

    def stopped(node):
        return (
            terminal_answer(node) is not None
            or depth(node) >= RAP_SETTINGS["max_depth"]
            or repeated_fact(node)
        )

    def ask(name, prompt):
        response_path = folder / f"{name}_response.json"
        already_saved = response_path.exists()

        output = rap_saved_json_request(folder, name, prompt)

        record = json.loads(
            response_path.read_text(encoding="utf-8")
        )
        request_records[name] = {
            "source": "saved" if already_saved else "new",
            "record": record,
        }
        return output

    def expand(node):
        if node.expanded or stopped(node):
            return

        prefix = f"node_{node.node_id:04d}"

        output = ask(
            f"{prefix}_actions",
            make_rap_action_prompt(item, problem, node.fact),
        )
        rule_ids = output.get("rule_ids")

        if (
            not isinstance(rule_ids, list)
            or any(
                type(i) is not int
                or not 0 <= i < len(problem["rules"])
                for i in rule_ids
            )
            or len(set(rule_ids)) != len(rule_ids)
            or len(rule_ids) > RAP_SETTINGS["candidate_actions"]
        ):
            raise ValueError("Invalid action response.")

        for rule_id in rule_ids:
            name = f"{prefix}_rule_{rule_id:03d}"

            transition = ask(
                f"{name}_transition",
                make_rap_transition_prompt(
                    item, problem, node.fact, rule_id
                ),
            )

            applicable = transition.get("applicable")
            next_fact = transition.get("next_fact")

            if type(applicable) is not bool:
                raise ValueError("Invalid applicability format.")

            if not applicable:
                if next_fact is not None:
                    raise ValueError("Inapplicable transition has a fact.")
                continue

            if (
                not isinstance(next_fact, dict)
                or set(next_fact) != {"entity", "property"}
                or any(
                    not isinstance(v, str) or not v.strip()
                    for v in next_fact.values()
                )
            ):
                raise ValueError("Invalid next-fact format.")

            evaluation = ask(
                f"{name}_evaluation",
                make_rap_evaluation_prompt(
                    problem, node.fact, rule_id, next_fact
                ),
            )
            score = evaluation.get("score")

            if (
                isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(score)
                or not 0 <= score <= 1
            ):
                raise ValueError("Invalid evaluation score.")

            child = new_node(
                next_fact, node, rule_id, float(score)
            )
            node.children.append(child)

        node.expanded = True

    def uct(parent, child):
        # Use the local reward as the prior for unvisited children.
        estimate = child.value if child.visits else child.reward
        exploration = RAP_SETTINGS["exploration_weight"] * math.sqrt(
            math.log(parent.visits + 1) / (child.visits + 1)
        )
        return estimate + exploration

    for iteration in range(RAP_SETTINGS["mcts_iterations"]):
        node = root

        # 1. Selection through the existing tree.
        while (
            not stopped(node)
            and node.expanded
            and node.children
        ):
            node = max(
                node.children,
                key=lambda child: uct(node, child),
            )
            if node.visits == 0:
                break

        # 2. Expansion and 3. Simulation.
        # During simulation, follow the largest local reward.
        while not stopped(node):
            expand(node)
            if not node.children:
                break
            node = max(node.children, key=lambda child: child.reward)

        path = path_to(node)
        rewards = [step.reward for step in path[1:]]

        # 4. Backpropagation: maximum observed mean future reward.
        for index, step in enumerate(path):
            future_rewards = rewards[max(0, index - 1):]
            observed = (
                sum(future_rewards) / len(future_rewards)
                if future_rewards else 0.0
            )
            step.value = (
                observed if step.visits == 0
                else max(step.value, observed)
            )
            step.visits += 1

        answer = terminal_answer(node)
        if answer is not None:
            completed.append({
                "answer": answer,
                "proof": [step.rule_id for step in path[1:]],
                "mean_reward": (
                    sum(rewards) / len(rewards) if rewards else 1.0
                ),
                "terminal_node_id": node.node_id,
            })

        print(
            f"Iteration {iteration + 1}/"
            f"{RAP_SETTINGS['mcts_iterations']} | "
            f"nodes={len(nodes)} | "
            f"terminal_answer={answer}",
            flush=True,
        )

    best = (
        max(completed, key=lambda trace: trace["mean_reward"])
        if completed else None
    )

    # Evaluate the selected proof only after search.
    proof_check = (
        check_cot_proof(problem, best["answer"], best["proof"])
        if best else None
    )

    records = list(request_records.values())
    usages = [
        entry["record"]["response"].get("usage") or {}
        for entry in records
    ]
    tokens = [usage.get("total_tokens") for usage in usages]

    result = {
        "question_id": problem["id"],
        "answer": best["answer"] if best else "INCOMPLETE",
        "proof": best["proof"] if best else [],
        "mean_reward": best["mean_reward"] if best else None,
        "proof_check": proof_check,
        "iterations": RAP_SETTINGS["mcts_iterations"],
        "node_count": len(nodes),
        "recorded_api_requests": len(records),
        "new_api_requests": sum(
            entry["source"] == "new" for entry in records
        ),
        "saved_responses_reused": sum(
            entry["source"] == "saved" for entry in records
        ),
        "total_tokens": (
            sum(tokens) if all(t is not None for t in tokens)
            else None
        ),
        "recorded_request_seconds": sum(
            entry["record"]["request_seconds"] for entry in records
        ),
        "tree": [
            {
                "node_id": node.node_id,
                "parent_id": (
                    node.parent.node_id if node.parent else None
                ),
                "fact": node.fact,
                "rule_id": node.rule_id,
                "reward": node.reward,
                "visits": node.visits,
                "value": node.value,
            }
            for node in nodes
        ],
    }

    (folder / "search_result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return result
