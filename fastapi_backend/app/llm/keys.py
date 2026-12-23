"""Learners' own keys: encrypted at rest, only the last four characters are ever shown again."""
from bson import ObjectId

from ..core.errors import AppError
from ..services import encryption_service as crypto
from .registry import PROVIDERS

PREFIXES = {"groq": "gsk_", "openai": "sk-", "anthropic": "sk-ant-"}


async def save_key(db, user_id: str, provider: str, key: str) -> None:
    if provider not in PROVIDERS:
        raise AppError(404, "Unknown provider")
    key = key.strip()
    if not 8 <= len(key) <= 300 or any(c.isspace() or not c.isprintable() for c in key):
        raise AppError(400, "That doesn’t look like an API key.")
    if not key.startswith(PREFIXES[provider]):
        raise AppError(400, f"{PROVIDERS[provider]} keys start with “{PREFIXES[provider]}”.")
    update = {"$set": {f"llm_keys.{provider}": crypto.encrypt(key), f"llm_key_hints.{provider}": key[-4:]}}
    if provider == "groq":
        update["$unset"] = {"byok_groq_key": ""}
    await db["users"].update_one({"_id": ObjectId(user_id)}, update)


async def delete_key(db, user_id: str, provider: str) -> None:
    if provider not in PROVIDERS:
        raise AppError(404, "Unknown provider")
    unset = {f"llm_keys.{provider}": "", f"llm_key_hints.{provider}": ""}
    if provider == "groq":
        unset["byok_groq_key"] = ""
    await db["users"].update_one({"_id": ObjectId(user_id)}, {"$unset": unset})


def stored(user, provider: str) -> str | None:
    """The encrypted value, including the older single Groq field."""
    return user.llm_keys.get(provider) or (user.byok_groq_key if provider == "groq" else None)


def own_key(user, provider: str) -> str | None:
    token = stored(user, provider)
    if not token:
        return None
    key = crypto.decrypt(token)
    if key is None:
        # Never fall back to the shared key: the learner chose to pay with their own.
        raise AppError(400, f"Your saved {PROVIDERS[provider]} key can no longer be read. Save it again in Settings.", code="key_unreadable")
    return key


def status(user) -> dict:
    return {p: {"saved": bool(stored(user, p)), "last4": user.llm_key_hints.get(p)} for p in PROVIDERS}
