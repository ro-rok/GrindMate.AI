from typing import Any, Optional, List
from bson import ObjectId
from pydantic import field_serializer, field_validator
from .common import MongoModel, PyObjectId


def topics_to_text(value: Any) -> Optional[str]:
    """
    Topics are stored as comma-separated text ("Array, Hash Table").
    Older admin edits and imports saved a list of names or {name, slug} objects;
    accept those too so one such question cannot break a whole company list.
    """
    if value is None or isinstance(value, str):
        return value
    names = [(t.get("name") or "") if isinstance(t, dict) else str(t) for t in value]
    return ", ".join(n.strip() for n in names if n and n.strip())


class QuestionPublic(MongoModel):
    title: str
    link: str
    difficulty: str
    frequency: int
    acceptance_rate: float
    timeframe: Optional[str] = None
    topics: Optional[str] = None
    company_id: Optional[PyObjectId] = None
    patterns: List[str] = []
    removed: bool = False
    source: str = "github_csv"  # "github_csv" | "leetcode_graphql"
    titleSlug: Optional[str] = None  # Used for GraphQL imports and URL routing

    @field_validator("topics", mode="before")
    @classmethod
    def normalize_topics(cls, v: Any) -> Optional[str]:
        return topics_to_text(v)

    @field_serializer("company_id")
    def serialize_company_id(self, v: Optional[PyObjectId]) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, ObjectId):
            return str(v)
        if isinstance(v, str):
            return v
        return str(v)


class QuestionWithSolved(QuestionPublic):
    solved: bool = False
    priority_score: Optional[float] = None


class SmartRandomResponse(QuestionPublic):
    priority_score: float
    reason: str


class QuestionListResponse(MongoModel):
    questions: List[QuestionWithSolved]
    next_cursor: Optional[str] = None
    has_more: bool
    total_count: int


