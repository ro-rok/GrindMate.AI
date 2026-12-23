from datetime import date, datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel

from .common import MongoModel


class UserPreferences(BaseModel):
    reduced_motion: bool = False
    theme: str = "dark"


class UserPublic(MongoModel):
    email: str
    role: str = "user"
    legacy_id: Optional[int] = None
    current_streak: int = 0
    longest_streak: int = 0
    last_solve_date: Optional[date] = None
    timezone: str = "UTC"
    rate_budget_tokens: int = 25000
    rate_budget_requests: int = 30
    rate_budget_reset_at: Optional[datetime] = None
    tutor_mode: str = "socratic"
    is_premium: bool = False
    preferences: UserPreferences = UserPreferences()
    security_question_id: Optional[int] = None


class UserSession(UserPublic):
    csrf_token: str


def public_user(doc: Dict[str, Any]) -> UserPublic:
    """Only the fields named on UserPublic ever leave the server."""
    fields = {k: v for k, v in doc.items() if k in UserPublic.model_fields and v is not None}
    if not isinstance(fields.get("preferences", {}), dict):
        fields.pop("preferences")
    fields["id"] = doc.get("_id", doc.get("id"))
    return UserPublic(**fields)


class UserInDB(MongoModel):
    email: str
    encrypted_password: str
    role: str = "user"
    legacy_id: Optional[int] = None
    current_streak: int = 0
    longest_streak: int = 0
    last_solve_date: Optional[date] = None
    timezone: str = "UTC"
    rate_budget_tokens: int = 25000
    rate_budget_requests: int = 30
    rate_budget_reset_at: Optional[datetime] = None
    byok_groq_key: Optional[str] = None  # legacy field; new keys live in llm_keys
    llm_keys: Dict[str, str] = {}
    llm_key_hints: Dict[str, str] = {}
    llm_preferences: Dict[str, Any] = {}
    learning_preferences: Dict[str, Any] = {}
    token_version: int = 0
    tutor_mode: str = "socratic"
    is_premium: bool = False
    preferences: Any = None
    security_question_id: Optional[int] = None
    security_answer_hash: Optional[str] = None

    @classmethod
    def from_doc(cls, doc: Dict[str, Any]) -> "UserInDB":
        fields = {k: v for k, v in doc.items() if k in cls.model_fields and v is not None}
        fields["id"] = doc["_id"]
        return cls(**fields)
