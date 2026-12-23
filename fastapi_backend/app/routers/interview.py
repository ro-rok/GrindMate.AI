"""Timed interviews, their replay, and the preparation report."""
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ..auth import CurrentUser
from ..db import get_database
from ..learning import interview, reports

router = APIRouter(tags=["interview"])


class Start(BaseModel):
    question_id: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=80)
    minutes: int = Field(default=35, ge=10, le=90)


class Advance(BaseModel):
    from_stage: str = Field(max_length=30)


class Say(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    code: str = Field(default="", max_length=20_000)
    ask_interviewer: bool = False


class Finish(BaseModel):
    external_result: Literal["accepted", "wrong_answer", "time_limit", "runtime_error", "not_run", "abandoned"]
    code: str = Field(default="", max_length=20_000)
    language: str = Field(default="", max_length=20)


@router.get("/interviews")
async def history(current_user: CurrentUser, db=Depends(get_database)):
    rows = await db["interviews"].find({"user_id": ObjectId(str(current_user.id))}, {"transcript": 0}).sort("created_at", -1).limit(30).to_list(length=30)
    titles = {p["_id"]: p["title"] async for p in db["problems"].find({"_id": {"$in": [r["question_id"] for r in rows]}}, {"title": 1})}
    return {"interviews": [{"id": str(r["_id"]), "title": titles.get(r["question_id"], "Removed question"), "status": r["status"],
                            "stage": r["stage"], "minutes": r["minutes"], "external_result": r.get("external_result"),
                            "started_at": r["created_at"].isoformat()} for r in rows]}


@router.post("/interviews", status_code=201)
async def start(body: Start, current_user: CurrentUser, db=Depends(get_database)):
    return await interview.start(db, current_user, body.question_id, body.company, body.minutes)


@router.get("/interviews/{interview_id}")
async def show(interview_id: str, current_user: CurrentUser, db=Depends(get_database)):
    return await interview.get(db, current_user.id, interview_id)


@router.post("/interviews/{interview_id}/advance")
async def advance(interview_id: str, body: Advance, current_user: CurrentUser, db=Depends(get_database)):
    return await interview.advance(db, current_user, interview_id, body.from_stage)


@router.post("/interviews/{interview_id}/pause")
async def pause(interview_id: str, current_user: CurrentUser, db=Depends(get_database)):
    return await interview.pause(db, current_user, interview_id, resume=False)


@router.post("/interviews/{interview_id}/resume")
async def resume(interview_id: str, current_user: CurrentUser, db=Depends(get_database)):
    return await interview.pause(db, current_user, interview_id, resume=True)


@router.post("/interviews/{interview_id}/messages")
async def say(interview_id: str, body: Say, current_user: CurrentUser, db=Depends(get_database)):
    return await interview.say(db, current_user, interview_id, body.text, body.code, body.ask_interviewer)


@router.post("/interviews/{interview_id}/finish")
async def finish(interview_id: str, body: Finish, current_user: CurrentUser, db=Depends(get_database)):
    return await interview.finish(db, current_user, interview_id, body.external_result, body.code, body.language)


@router.get("/interviews/{interview_id}/replay")
async def replay(interview_id: str, current_user: CurrentUser, db=Depends(get_database)):
    return await interview.replay(db, current_user.id, interview_id)


@router.post("/interviews/{interview_id}/retrospective")
async def retrospective(interview_id: str, current_user: CurrentUser, db=Depends(get_database)):
    return await interview.retrospective(db, current_user, interview_id)


@router.get("/reports/preparation")
async def preparation(current_user: CurrentUser, days: int = Query(default=30, ge=7, le=365), db=Depends(get_database)):
    return await reports.report(db, current_user, days)
