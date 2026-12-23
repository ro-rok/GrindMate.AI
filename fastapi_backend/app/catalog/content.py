"""
Problem text. Fetched once from LeetCode's public GraphQL endpoint (a fixed address, keyed by the
slug of a problem already in the catalog) and cached. Turn off with LEETCODE_CONTENT_FETCH=false.
"""
import logging
import re

import httpx
from bs4 import BeautifulSoup

from ..config import get_settings
from ..core.clock import utcnow

logger = logging.getLogger("grindmate")
URL = "https://leetcode.com/graphql"
QUERY = """query q($slug: String!) { question(titleSlug: $slug) {
  questionId content exampleTestcases isPaidOnly codeSnippets { lang langSlug code } } }"""


async def ensure_content(db, problem: dict) -> dict:
    """The problem with its text filled in when it can be had. Never raises."""
    if problem.get("leetcode_content") or problem.get("statement") or not get_settings().leetcode_content_fetch:
        return problem
    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=False) as client:
            response = await client.post(URL, json={"query": QUERY, "variables": {"slug": problem["slug"]}},
                                         headers={"Content-Type": "application/json", "User-Agent": "GrindMate"})
        response.raise_for_status()
        question = (response.json().get("data") or {}).get("question") or {}
    except (httpx.HTTPError, ValueError):
        logger.info("Problem text unavailable for %s", problem.get("slug"))
        return problem
    # Paid problems are never read around: no content means the learner reads it on LeetCode.
    if question.get("isPaidOnly") or not question.get("content"):
        return problem
    changes = {
        "leetcode_content": question["content"][:100_000],
        "leetcode_code_snippets": (question.get("codeSnippets") or [])[:40],
        "leetcode_question_id": question.get("questionId"),
        "leetcode_example_testcases": (question.get("exampleTestcases") or "")[:5000],
        "content_fetched_at": utcnow(),
    }
    await db["problems"].update_one({"_id": problem["_id"]}, {"$set": changes})
    return {**problem, **changes}


def statement_parts(problem: dict) -> dict:
    """Plain-text statement, examples and constraints for grounding the tutor."""
    text = problem.get("statement") or ""
    if not text and problem.get("leetcode_content"):
        text = BeautifulSoup(problem["leetcode_content"], "html.parser").get_text().replace("\xa0", " ")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    constraints = problem.get("constraints") or ""
    examples = problem.get("examples") or ""
    cut = re.search(r"\bConstraints:\s*", text)
    if cut and not constraints:
        text, constraints = text[:cut.start()].strip(), text[cut.end():].split("Follow-up")[0].strip()
    first = re.search(r"\bExample\s*1\s*:", text)
    if first and not examples:
        text, examples = text[:first.start()].strip(), text[first.start():].strip()
    return {"statement": text[:3000], "examples": str(examples)[:1500], "constraints": str(constraints)[:800]}
