from zoneinfo import available_timezones

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, EmailStr, Field, ValidationError
from pymongo.errors import DuplicateKeyError

from ..auth import CurrentUser
from ..config import get_settings
from ..core.errors import AppError
from ..core.security import DUMMY_HASH, create_access_token, hash_secret, sha256, verify_secret
from ..db import get_database
from ..models.user import UserPublic, UserSession, public_user
from ..services import auth_service as tokens
from ..services import throttle
from ..services.security_question_service import (
    get_security_question_by_id,
    get_security_questions,
    hash_security_answer,
    verify_security_answer,
)

router = APIRouter(tags=["auth"])


# Typed bodies: a JSON object where a string belongs (a MongoDB operator, say) is refused.
class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class Registration(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=256)
    timezone: str | None = None
    security_question_id: int | None = None
    security_answer: str | None = Field(default=None, max_length=200)


class ResetStart(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class ResetFinish(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    security_answer: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=6, max_length=256)


async def read_body(request: Request, model: type[BaseModel]):
    """The web app sends flat JSON; the older one wrapped it in {"user": ...}."""
    try:
        data = await request.json()
        if isinstance(data, dict) and isinstance(data.get("user"), dict):
            data = data["user"]
        return model.model_validate(data)
    except ValidationError as exc:
        field = str(exc.errors()[0]["loc"][-1]) if exc.errors()[0]["loc"] else "request"
        messages = {"email": "Enter a valid email address", "password": "Password must be at least 6 characters",
                    "new_password": "Password must be at least 6 characters"}
        raise AppError(422, messages.get(field, f"Check the {field.replace('_', ' ')} field"))
    except ValueError:
        raise AppError(422, "Send a JSON body")


def cookie_flags(request: Request) -> dict:
    https = request.url.scheme == "https" or get_settings().backend_base_url.startswith("https://")
    # None is needed while the site and the API are on different sites; the Origin check covers CSRF.
    return {"secure": https, "samesite": "none" if https else "lax", "path": "/"}


def set_auth_cookies(request: Request, response: Response, access: str, refresh: str, csrf: str) -> None:
    s, flags = get_settings(), cookie_flags(request)
    week = s.refresh_token_expire_days * 86400
    response.set_cookie(s.access_token_cookie_name, access, httponly=True, max_age=s.access_token_expire_minutes * 60, **flags)
    response.set_cookie(s.refresh_token_cookie_name, refresh, httponly=True, max_age=week, **flags)
    response.set_cookie(s.csrf_token_cookie_name, csrf, httponly=False, max_age=week, **flags)


async def start_session(db, request: Request, response: Response, doc: dict) -> dict:
    user_id = str(doc["_id"])
    refresh = await tokens.issue_refresh_token(db, user_id)
    csrf = tokens.new_token()
    set_auth_cookies(request, response, create_access_token(user_id, int(doc.get("token_version", 0))), refresh, csrf)
    return {**public_user(doc).model_dump(), "csrf_token": csrf}


@router.post("/users", response_model=UserSession, status_code=status.HTTP_201_CREATED)
@router.post("/users.json", response_model=UserSession, status_code=status.HTTP_201_CREATED)
async def register_user(request: Request, response: Response, db: AsyncIOMotorDatabase = Depends(get_database)):
    body = await read_body(request, Registration)
    email = str(body.email)
    taken = AppError(422, "Email already taken")
    if await db["users"].find_one({"email": email}):
        raise taken
    doc: dict = {"email": email, "encrypted_password": hash_secret(body.password), "token_version": 0}
    # Streaks count days in the learner's own timezone
    if body.timezone in available_timezones():
        doc["timezone"] = body.timezone
    if body.security_question_id is not None:
        if not body.security_answer:
            raise AppError(422, "Security answer is required when security question is provided")
        if not get_security_question_by_id(body.security_question_id):
            raise AppError(422, "Invalid security question ID")
        doc["security_question_id"] = body.security_question_id
        doc["security_answer_hash"] = hash_security_answer(body.security_answer)
    try:
        doc["_id"] = (await db["users"].insert_one(doc)).inserted_id
    except DuplicateKeyError:
        raise taken
    return await start_session(db, request, response, doc)


@router.post("/users/sign_in", response_model=UserSession)
@router.post("/users/sign_in.json", response_model=UserSession)
async def login_user(request: Request, response: Response, db: AsyncIOMotorDatabase = Depends(get_database)):
    body = await read_body(request, Credentials)
    # Counted per account too, so changing address does not buy more guesses.
    await throttle.hit(db, "sign_in", body.email, limit=15, window_seconds=900)
    doc = await db["users"].find_one({"email": body.email})
    ok = verify_secret(body.password, doc.get("encrypted_password", "") if doc else DUMMY_HASH)
    if not doc or not ok:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return await start_session(db, request, response, doc)


@router.post("/auth/refresh")
async def refresh_token(request: Request, response: Response, db: AsyncIOMotorDatabase = Depends(get_database)):
    s = get_settings()
    old = request.cookies.get(s.refresh_token_cookie_name)
    refused = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Log in again.")
    if not old:
        raise refused
    rotated = await tokens.rotate_refresh_token(db, old)
    if not rotated:
        raise refused
    user_id, new = rotated
    doc = await db["users"].find_one({"_id": ObjectId(user_id)})
    if not doc:
        raise refused
    # The CSRF token lasts as long as the session: replacing it broke other open tabs.
    csrf = request.cookies.get(s.csrf_token_cookie_name) or tokens.new_token()
    set_auth_cookies(request, response, create_access_token(user_id, int(doc.get("token_version", 0))), new, csrf)
    return {"message": "Token refreshed successfully", "csrf_token": csrf, "user": public_user(doc).model_dump()}


@router.get("/csrf-token")
async def get_csrf_token(request: Request, current_user: CurrentUser):
    token = request.cookies.get(get_settings().csrf_token_cookie_name)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="CSRF token not found. Please log in again.")
    return {"csrf_token": token}


@router.delete("/users/sign_out", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/users/sign_out.json", status_code=status.HTTP_204_NO_CONTENT)
async def logout_user(request: Request, response: Response, db: AsyncIOMotorDatabase = Depends(get_database)):
    s = get_settings()
    token = request.cookies.get(s.refresh_token_cookie_name)
    if token:
        await tokens.revoke_token(db, token)
    clear_auth_cookies(request, response)


def clear_auth_cookies(request: Request, response: Response) -> None:
    s, flags = get_settings(), cookie_flags(request)
    for name in (s.access_token_cookie_name, s.refresh_token_cookie_name, s.csrf_token_cookie_name):
        response.delete_cookie(name, httponly=name != s.csrf_token_cookie_name, **flags)


@router.get("/users/current", response_model=UserPublic)
@router.get("/users/current.json", response_model=UserPublic)
async def current_user(user: CurrentUser):
    return public_user({**user.model_dump(), "_id": user.id})


@router.get("/auth/security-questions")
@router.get("/auth/security-questions.json")
async def security_questions():
    return {"questions": get_security_questions()}


@router.post("/auth/forget-password/initiate")
@router.post("/auth/forget-password/initiate.json")
async def forget_password_initiate(request: Request, db: AsyncIOMotorDatabase = Depends(get_database)):
    body = await read_body(request, ResetStart)
    await throttle.hit(db, "reset_start", body.email, limit=10, window_seconds=3600)
    doc = await db["users"].find_one({"email": body.email})
    question_id = doc.get("security_question_id") if doc and doc.get("security_answer_hash") else None
    if not get_security_question_by_id(question_id):
        # Answer every address alike, with a question that stays the same for that address,
        # so this cannot be used to find out who has an account.
        questions = get_security_questions()
        question_id = questions[int(sha256(get_settings().secret_key + body.email.lower()), 16) % len(questions)]["id"]
    question = get_security_question_by_id(question_id)
    return {"security_question_id": question["id"], "security_question": question["question"]}


@router.post("/auth/forget-password/verify")
@router.post("/auth/forget-password/verify.json")
async def forget_password_verify(request: Request, db: AsyncIOMotorDatabase = Depends(get_database)):
    body = await read_body(request, ResetFinish)
    # Answers are easy to guess, so only a few tries an hour are allowed per account.
    await throttle.hit(db, "reset_verify", body.email, limit=5, window_seconds=3600)
    doc = await db["users"].find_one({"email": body.email})
    ok = verify_security_answer(body.security_answer, (doc or {}).get("security_answer_hash") or DUMMY_HASH)
    if not doc or not doc.get("security_answer_hash") or not ok:
        raise AppError(401, "Those details don’t match an account.")
    await db["users"].update_one({"_id": doc["_id"]}, {"$set": {"encrypted_password": hash_secret(body.new_password)}})
    # Whoever had the old password must not stay signed in.
    await tokens.revoke_all_sessions(db, doc["_id"])
    return {"message": "Password reset successfully. Please log in with your new password."}
