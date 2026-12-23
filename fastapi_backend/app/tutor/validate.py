"""
A last check on what the model wrote. It catches the obvious ways a reply goes past its level
(code too early, a finished skeleton, naming the technique at level 1). It cannot catch every
leak written in ordinary prose; docs/HINT_POLICY.md records that limit.
"""
import re

FENCE = re.compile(r"```[ \t]*([A-Za-z0-9+#_-]*)[^\n]*\n(.*?)(```|\Z)", re.S)
REAL_LANGUAGES = {"python", "py", "java", "cpp", "c++", "c", "csharp", "c#", "javascript", "js", "typescript", "ts", "go",
                  "golang", "rust", "kotlin", "swift", "ruby", "scala", "php"}
CODE_LINE = re.compile(
    r"^\s*(def \w+\s*\(.*\)\s*(->.*)?:\s*$|class \w+.*[:{]\s*$|(public|private|protected)\s+[\w<>\[\], ]+\s+\w+\s*\(|"
    r"function \w+\s*\(.*\)\s*\{|#include\s*<|(for|while|if)\s*\(.*\)\s*\{\s*$|for \w+(, \w+)* in .+:\s*$|"
    r"(const|let|var|int|long|auto)\s+\w+\s*=.*;\s*$|return .+;\s*$|\w+(\[.*\])?\s*[-+*/]?=\s*.+;\s*$)")
TECHNIQUES = ("hash map", "hashmap", "hash table", "hash set", "two pointer", "two-pointer", "sliding window",
              "dynamic programming", "memoiz", "binary search", "priority queue", "min-heap", "max-heap", "monotonic",
              "breadth-first", "depth-first", "bfs", "dfs", "trie", "union find", "union-find", "disjoint set",
              "greedy", "backtracking", "prefix sum", "topological", "segment tree", "divide and conquer")


def _code_lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if CODE_LINE.match(line))


def violations(text: str, level: int, context: str = "") -> list[str]:
    """`context` is the problem and the learner's own words: repeating those is not a leak."""
    found: list[str] = []
    if level >= 6:
        return found
    blocks = [(m.group(1).lower(), m.group(2)) for m in FENCE.finditer(text)]
    if level <= 3:
        if blocks:
            found.append("it contains a code block")
        elif _code_lines(text) >= 2:
            found.append("it contains code")
    elif level == 4:
        if any(lang in REAL_LANGUAGES or _code_lines(body) >= 2 for lang, body in blocks) or _code_lines(FENCE.sub("", text)) >= 2:
            found.append("it is real code, not pseudocode")
    elif level == 5:
        for _, body in blocks:
            if len([ln for ln in body.splitlines() if ln.strip()]) >= 4 and "TODO" not in body:
                found.append("the skeleton is filled in: there is no TODO left")
                break
    if level == 1:
        said, known = text.lower(), context.lower()
        named = [t for t in TECHNIQUES if re.search(rf"\b{re.escape(t)}", said) and t not in known]
        if named:
            found.append("it names a technique")
    return found
