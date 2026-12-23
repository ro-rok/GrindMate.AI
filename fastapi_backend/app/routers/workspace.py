"""Drafts and notes, saved versions, finishing an attempt, and the timeline. Always the signed-in learner's own."""
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth import CurrentUser
from ..catalog import store
from ..core.errors import AppError, oid
from ..db import get_database
from ..learning import progress, workspace

router = APIRouter(tags=["workspace"])


class WorkspaceSave(BaseModel):
    base_version: int = Field(ge=0)
    code: str | None = None
    language: str | None = None
    notes: str | None = None
    plan: str | None = None
    approach_initial: str | None = None
    approach_revised: str | None = None
    approach_final: str | None = None
    reflection: str | None = None


class Snapshot(BaseModel):
    code: str = Field(default="", max_length=20_000)
    language: str = Field(default="", max_length=20)
    label: str = Field(default="", max_length=80)
    explanation: str = Field(default="", max_length=2000)
    time_complexity: str = Field(default="", max_length=60)
    space_complexity: str = Field(default="", max_length=60)
    external_result: Literal["not_run", "accepted", "wrong_answer", "time_limit", "runtime_error"] = "not_run"


class Finish(BaseModel):
    outcome: Literal["solved", "stuck", "abandoned"]
    seconds: int = Field(default=0, ge=0, le=progress.MAX_SECONDS)
    client_key: str | None = Field(default=None, max_length=80)


async def _problem_id(db, ref: str) -> ObjectId:
    return (await store.require_problem(db, ref))["_id"]


@router.get("/questions/{question_ref}/workspace")
async def load(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    return await workspace.load(db, current_user.id, await _problem_id(db, question_ref))


@router.put("/questions/{question_ref}/workspace")
async def save(question_ref: str, body: WorkspaceSave, current_user: CurrentUser, db=Depends(get_database)):
    fields = body.model_dump(exclude={"base_version"}, exclude_unset=True)
    return await workspace.save(db, current_user.id, await _problem_id(db, question_ref), body.base_version, fields)


@router.delete("/questions/{question_ref}/workspace", status_code=204)
async def clear(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    await db["workspaces"].delete_many({"user_id": ObjectId(str(current_user.id)), "question_id": await _problem_id(db, question_ref)})


@router.get("/questions/{question_ref}/snapshots")
async def list_snapshots(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    return {"snapshots": await workspace.snapshots(db, current_user.id, await _problem_id(db, question_ref))}


@router.post("/questions/{question_ref}/snapshots", status_code=201)
async def add_snapshot(question_ref: str, body: Snapshot, current_user: CurrentUser, db=Depends(get_database)):
    if not body.code.strip() and not body.explanation.strip():
        raise AppError(400, "There is nothing to save yet.")
    return await workspace.add_snapshot(db, current_user.id, await _problem_id(db, question_ref), body.model_dump())


@router.delete("/snapshots/{snapshot_id}", status_code=204)
async def delete_snapshot(snapshot_id: str, current_user: CurrentUser, db=Depends(get_database)):
    await db["code_snapshots"].delete_one({"_id": oid(snapshot_id), "user_id": ObjectId(str(current_user.id))})


@router.get("/snapshots/compare")
async def compare(before: str, after: str, current_user: CurrentUser, db=Depends(get_database)):
    return await workspace.compare(db, current_user.id, before, after)


@router.post("/questions/{question_ref}/attempts/finish")
async def finish(question_ref: str, body: Finish, current_user: CurrentUser, db=Depends(get_database)):
    problem = await store.require_problem(db, question_ref)
    if body.outcome == "solved":
        attempt = await progress.mark_solved(db, current_user, problem, body.seconds, body.client_key)
    else:
        attempt = await progress.close_attempt(db, current_user, problem["_id"], body.outcome, body.seconds, body.client_key)
    return workspace.attempt_public(attempt)


@router.get("/questions/{question_ref}/timeline")
async def timeline(question_ref: str, current_user: CurrentUser, db=Depends(get_database)):
    return await workspace.timeline(db, current_user.id, await _problem_id(db, question_ref))
