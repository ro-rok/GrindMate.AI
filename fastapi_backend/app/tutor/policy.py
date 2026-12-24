"""The six help levels. A reply may use at most the highest level the learner has opened."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Level:
    number: int
    name: str
    allowed: str
    forbidden: str


LEVELS = {level.number: level for level in (
    Level(1, "Clarify Constraints",
          "Help the learner understand the problem: restate it, probe input sizes, edge cases and ambiguities, and walk through the examples in the statement. If it gives none, do not present one as given: say that any example you use is your own.",
          "Do not name or suggest any data structure, algorithm, technique or approach. No pseudocode. No code."),
    Level(2, "Identify Pattern",
          "Help the learner notice which family of technique fits, using questions about what the brute force repeats and what would have to be remembered.",
          "Do not lay out the steps of the solution. No pseudocode. No code."),
    Level(3, "High-Level Approach",
          "Describe the approach in plain sentences or a short numbered list, with its time and space complexity.",
          "No pseudocode. No code. No variable-by-variable walkthrough."),
    Level(4, "Pseudocode",
          "Give language-neutral pseudocode that shows the structure, leaving some details for the learner.",
          "No code in any real programming language."),
    Level(5, "Code Skeleton",
          "Give a skeleton in the learner's language: signature and structure, with TODO comments where the key logic goes.",
          "Do not fill in the TODOs. The skeleton must not solve the problem."),
    Level(6, "Full Solution",
          "Give a complete commented solution, its complexity and the edge cases it handles.",
          "Do not claim the code has been run or accepted."),
)}

MODES = {
    "socratic": "Lead with a question the learner can answer, then give only as much as moves them one step.",
    "eli5": "Use plain words and one everyday analogy. Explain any term before using it.",
    "interview": "Act as a fair interviewer: ask for reasoning, complexity and edge cases, and be direct about gaps.",
    "code_review": "Review the learner's draft: what is right, the most important problem, and what to check next. Point at lines; do not rewrite the solution.",
}
MODE_ALIASES = {"interviewer": "interview"}


def mode_of(value: str | None) -> str:
    value = MODE_ALIASES.get(value or "", value or "socratic")
    return value if value in MODES else "socratic"
