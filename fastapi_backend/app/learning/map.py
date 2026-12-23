"""
The DSA knowledge map and the learning paths. Both are written and reviewed by hand (no model
invents them). A node is matched to problems by topic label. Prerequisites must not form a loop.

A node's state comes only from recorded attempts:
  unassessed    no finished attempt on a problem with this topic
  independent   two or more different problems solved without solution help, and the latest attempt was one of them
  practising    at least one solve alone, or with level 2 or 3 help
  needs_help    attempts exist, but only unfinished ones or solves that needed level 4 to 6
Solves recorded before attempts were tracked say nothing about help used, so they do not count.
"""
from bson import ObjectId

from ..models.question import topics_to_text


def _node(node_id, title, topics, after=(), about=""):
    return {"id": node_id, "title": title, "topics": topics, "prerequisites": list(after), "about": about}


NODES = [
    _node("arrays", "Arrays and strings", ["Array", "String"], (), "Indexing, traversal, in-place updates."),
    _node("hashing", "Hashing", ["Hash Table"], ("arrays",), "Trading memory for constant-time lookup."),
    _node("two_pointers", "Two pointers", ["Two Pointers"], ("arrays",), "Moving two indices so no pair is checked twice."),
    _node("sliding_window", "Sliding window", ["Sliding Window"], ("two_pointers", "hashing"), "Keeping a running summary of a moving range."),
    _node("prefix_sum", "Prefix sums", ["Prefix Sum"], ("arrays",), "Answering range questions from running totals."),
    _node("sorting", "Sorting", ["Sorting"], ("arrays",), "What order buys you, and what it costs."),
    _node("binary_search", "Binary search", ["Binary Search"], ("sorting",), "Halving a range that has a monotonic property."),
    _node("stack", "Stacks and monotonic stacks", ["Stack", "Monotonic Stack"], ("arrays",), "Last in, first out, and the next greater element."),
    _node("linked_list", "Linked lists", ["Linked List"], ("two_pointers",), "Pointer surgery without losing nodes."),
    _node("recursion", "Recursion", ["Recursion", "Divide and Conquer"], ("stack",), "Base case, smaller case, combine."),
    _node("trees", "Trees", ["Tree", "Binary Tree"], ("recursion",), "Traversals and what each subtree returns."),
    _node("bst", "Binary search trees", ["Binary Search Tree"], ("trees", "binary_search"), "Using the ordering property."),
    _node("heap", "Heaps", ["Heap (Priority Queue)"], ("trees", "sorting"), "Repeatedly taking the smallest or largest."),
    _node("backtracking", "Backtracking", ["Backtracking"], ("recursion",), "Choose, explore, undo."),
    _node("graphs", "Graph traversal", ["Graph", "Depth-First Search", "Breadth-First Search"], ("trees", "hashing"), "Visiting each state once."),
    _node("union_find", "Union find", ["Union Find"], ("graphs",), "Merging groups and asking who is connected."),
    _node("topological", "Topological order", ["Topological Sort"], ("graphs",), "Ordering tasks that depend on each other."),
    _node("greedy", "Greedy", ["Greedy"], ("sorting",), "When a local choice can be proved safe."),
    _node("dp", "Dynamic programming", ["Dynamic Programming", "Memoization"], ("recursion",), "State, choice, recurrence, order."),
    _node("trie", "Tries", ["Trie"], ("trees", "hashing"), "Sharing prefixes."),
]
BY_ID = {n["id"]: n for n in NODES}

PATHS = [
    {"id": "foundations", "title": "Foundations", "about": "The structures everything else is built on.",
     "nodes": ["arrays", "hashing", "two_pointers", "sorting", "binary_search", "stack", "linked_list"]},
    {"id": "interview_core", "title": "Interview core", "about": "What screens most often build on.",
     "nodes": ["arrays", "hashing", "two_pointers", "sliding_window", "stack", "recursion", "trees", "sorting",
               "binary_search", "bst", "heap", "graphs"]},
    {"id": "advanced", "title": "Search and optimisation", "about": "After the core: exploring choices and reusing answers.",
     "nodes": ["arrays", "stack", "recursion", "backtracking", "trees", "hashing", "graphs", "union_find",
               "topological", "sorting", "greedy", "dp", "trie"]},
]


def topics_of(problem: dict) -> set[str]:
    return {t.strip() for t in (topics_to_text(problem.get("topics")) or "").split(",") if t.strip()}


def nodes_of(problem: dict) -> list[str]:
    topics = topics_of(problem)
    return [n["id"] for n in NODES if topics & set(n["topics"])]


def state_of(attempts: list[dict]) -> str:
    """`attempts` are this node's finished attempts, oldest first."""
    if not attempts:
        return "unassessed"
    alone = {a["question_id"] for a in attempts if a.get("outcome") == "solved_independent"}
    if len(alone) >= 2 and attempts[-1].get("outcome") == "solved_independent":
        return "independent"
    if alone or any(a.get("outcome") == "solved_assisted" and a.get("max_level", 0) <= 3 for a in attempts):
        return "practising"
    return "needs_help"


async def finished_attempts(db, user_id) -> list[dict]:
    return await db["attempts"].find(
        {"user_id": ObjectId(str(user_id)), "status": "closed", "retracted": False}).sort("ended_at", 1).to_list(length=5000)


async def knowledge(db, user_id) -> dict:
    attempts = await finished_attempts(db, user_id)
    ids = list({a["question_id"] for a in attempts})
    problems = {p["_id"]: p async for p in db["problems"].find({"_id": {"$in": ids}}, {"topics": 1, "title": 1})}
    per_node: dict = {n["id"]: [] for n in NODES}
    for a in attempts:
        for node in nodes_of(problems.get(a["question_id"], {})):
            per_node[node].append(a)
    nodes = []
    for n in NODES:
        rows = per_node[n["id"]]
        nodes.append({**n, "state": state_of(rows), "attempts": len(rows),
                      "evidence": [{"attempt_id": str(a["_id"]), "question_id": str(a["question_id"]),
                                    "title": problems.get(a["question_id"], {}).get("title", ""), "outcome": a.get("outcome"),
                                    "max_level": a.get("max_level", 0)} for a in rows[-5:]]})
    return {"nodes": nodes, "rules": {
        "unassessed": "No finished attempt on this topic yet.",
        "needs_help": "Only unfinished attempts, or solves that needed level 4 to 6.",
        "practising": "Solved alone once, or with level 2 or 3 help.",
        "independent": "Two different problems solved without solution help, the latest one among them."}}
