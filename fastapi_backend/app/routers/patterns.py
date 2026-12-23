"""The names used to group problems by technique."""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..auth import AdminUser
from ..services.pattern_service import get_pattern_service

router = APIRouter(prefix="/patterns", tags=["patterns"])


class DeriveRequest(BaseModel):
    topics: str = Field(max_length=500)


@router.get("/")
async def all_patterns():
    return get_pattern_service().get_all_patterns()


@router.post("/derive")
async def derive(request: DeriveRequest):
    return {"topics": request.topics, "patterns": get_pattern_service().derive_patterns(request.topics)}


@router.post("/reload")
async def reload_config(admin: AdminUser):
    return {"reloaded": get_pattern_service().reload_if_modified()}
