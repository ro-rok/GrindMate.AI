"""The signed-in learner: streak, numbers, model keys and settings, and leaving."""
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from ..auth import CurrentUser
from ..core.clock import valid_zone
from ..core.errors import AppError
from ..core.security import verify_secret
from ..db import get_database
from ..learning import analytics, progress
from ..llm import keys, registry
from ..llm import service as llm
from ..models.user import public_user
from ..services import account, throttle
from ..services.security_question_service import get_security_question_by_id, hash_security_answer
from .auth import clear_auth_cookies

router = APIRouter(tags=["users"])


class GroqKey(BaseModel):
    groq_api_key: str = Field(max_length=400)


class ApiKey(BaseModel):
    api_key: str = Field(max_length=400)


class ModelChoice(BaseModel):
    provider: str = Field(max_length=20)
    model: str = Field(max_length=80)
    effort: str = Field(max_length=10)


class Settings(BaseModel):
    timezone: str | None = Field(default=None, max_length=64)
    preferences: dict[str, Any] | None = None
    security_question_id: int | None = None
    security_answer: str | None = Field(default=None, max_length=200)
    current_password: str | None = Field(default=None, max_length=200)
    review_intervals: list[int] | None = Field(default=None, max_length=6)


@router.get("/users/me/streak")
async def streak(current_user: CurrentUser, db=Depends(get_database)):
    return await progress.streak(db, current_user)


@router.get("/users/me/analytics")
async def my_analytics(current_user: CurrentUser, db=Depends(get_database)):
    return await analytics.summary(db, current_user)


@router.post("/users/reset_progress", status_code=204)
@router.post("/users/reset_progress.json", status_code=204)
async def reset_progress(body: dict, current_user: CurrentUser, db=Depends(get_database)):
    # Only ever the signed-in learner; a user_id in the request is ignored.
    problem_ids = None
    if body.get("company_id"):
        if not ObjectId.is_valid(str(body["company_id"])):
            raise AppError(400, "Invalid company_id")
        problem_ids = await db["associations"].distinct("problem_id", {"company_id": ObjectId(str(body["company_id"]))})
    await account.reset_progress(db, ObjectId(str(current_user.id)), problem_ids)


# ---- tutor models and keys ----

async def _llm_settings(db, user_id: str) -> dict:
    from ..models.user import UserInDB

    user = UserInDB.from_doc(await db["users"].find_one({"_id": ObjectId(user_id)}))
    status = keys.status(user)
    try:
        chosen = llm.resolve(user)
        current = {"provider": chosen.model.provider, "model": chosen.model.id, "effort": chosen.effort,
                   "own_key": chosen.own, "problem": None}
    except AppError as exc:
        current = {**(user.llm_preferences or {}), "own_key": False, "problem": exc.message}
    return {"providers": [{"id": p, "name": name, **status[p]} for p, name in registry.PROVIDERS.items()],
            "models": registry.public_models(), "current": current,
            "billing_note": "With your own key the provider bills you directly, at its own prices. "
                            "GrindMate never switches you to another model or payer without asking."}


@router.get("/users/me/llm")
async def llm_settings(current_user: CurrentUser, db=Depends(get_database)):
    return await _llm_settings(db, str(current_user.id))


@router.put("/users/me/llm/keys/{provider}")
async def save_key(provider: str, body: ApiKey, current_user: CurrentUser, db=Depends(get_database)):
    await throttle.hit(db, "save_key", str(current_user.id), 10, 3600)
    await keys.save_key(db, str(current_user.id), provider, body.api_key)
    return await _llm_settings(db, str(current_user.id))


@router.delete("/users/me/llm/keys/{provider}")
async def delete_key(provider: str, current_user: CurrentUser, db=Depends(get_database)):
    await keys.delete_key(db, str(current_user.id), provider)
    return await _llm_settings(db, str(current_user.id))


@router.put("/users/me/llm/preferences")
async def choose_model(body: ModelChoice, current_user: CurrentUser, db=Depends(get_database)):
    model = registry.find(body.provider, body.model)
    if not model:
        raise AppError(400, "Unknown model", code="model_unknown")
    if body.effort not in model.efforts:
        raise AppError(400, f"{model.label} does not support “{body.effort}” effort.", code="effort_unsupported")
    if not model.free and not keys.stored(current_user, model.provider):
        raise AppError(400, f"Add your {registry.PROVIDERS[model.provider]} key first.", code="key_required")
    await db["users"].update_one({"_id": ObjectId(str(current_user.id))}, {"$set": {"llm_preferences": body.model_dump()}})
    return await _llm_settings(db, str(current_user.id))


@router.post("/users/me/byok")
async def set_groq_key(body: GroqKey, current_user: CurrentUser, db=Depends(get_database)):
    await throttle.hit(db, "save_key", str(current_user.id), 10, 3600)
    await keys.save_key(db, str(current_user.id), "groq", body.groq_api_key)
    return {"success": True, "message": "Your Groq key is saved. Groq now bills these requests to you.", "byok_enabled": True}


@router.delete("/users/me/byok")
async def remove_groq_key(current_user: CurrentUser, db=Depends(get_database)):
    await keys.delete_key(db, str(current_user.id), "groq")
    return {"success": True, "message": "Your Groq key is removed.", "byok_enabled": False}


@router.get("/users/me/byok/status")
async def groq_key_status(current_user: CurrentUser):
    enabled = bool(keys.stored(current_user, "groq"))
    return {"success": True, "message": "BYOK enabled" if enabled else "BYOK not enabled", "byok_enabled": enabled}


# ---- account ----

@router.patch("/users/me")
async def update_settings(body: Settings, current_user: CurrentUser, db=Depends(get_database)):
    user_id = ObjectId(str(current_user.id))
    changes: dict = {}
    if body.timezone is not None:
        if not valid_zone(body.timezone):
            raise AppError(422, "Unknown timezone")
        changes["timezone"] = body.timezone
    if body.preferences is not None:
        allowed = {"reduced_motion": bool, "theme": str}
        for name, value in body.preferences.items():
            if name in allowed and isinstance(value, allowed[name]):
                changes[f"preferences.{name}"] = value[:20] if isinstance(value, str) else value
    if body.review_intervals is not None:
        days = body.review_intervals
        if not days or any(not 1 <= d <= 365 for d in days) or sorted(set(days)) != days:
            raise AppError(422, "Review gaps must be different whole days from 1 to 365, smallest first.")
        changes["learning_preferences.review_intervals"] = days
    if body.security_question_id is not None:
        # A recovery answer is a second way into the account, so changing it needs the password.
        await throttle.hit(db, "password_check", str(user_id), 10, 900)
        doc = await db["users"].find_one({"_id": user_id})
        if not body.current_password or not verify_secret(body.current_password, doc.get("encrypted_password", "")):
            raise AppError(403, "Enter your current password to change the recovery question.", code="password_required")
        if not (body.security_answer or "").strip():
            raise AppError(422, "Security answer is required when updating security question")
        if not get_security_question_by_id(body.security_question_id):
            raise AppError(422, "Invalid security question ID")
        changes["security_question_id"] = body.security_question_id
        changes["security_answer_hash"] = hash_security_answer(body.security_answer)
    if not changes:
        raise AppError(400, "No update data provided")
    doc = await db["users"].find_one({"_id": user_id})
    if not isinstance(doc.get("preferences"), dict) and any(k.startswith("preferences.") for k in changes):
        await db["users"].update_one({"_id": user_id}, {"$set": {"preferences": {}}})
    await db["users"].update_one({"_id": user_id}, {"$set": changes})
    return public_user(await db["users"].find_one({"_id": user_id}))


@router.delete("/users/me", status_code=204)
async def delete_account(current_user: CurrentUser, request: Request, response: Response, db=Depends(get_database)):
    await account.delete_account(db, ObjectId(str(current_user.id)))
    clear_auth_cookies(request, response)
