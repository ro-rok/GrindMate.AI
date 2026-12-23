from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from ..auth import CurrentUser
from ..db import get_database
from ..services.chat import generate_chat_reply
from ..services.encryption_service import get_encryption_service
from ..services.rate_limit_service import RateLimitService


router = APIRouter(tags=["chats"])


@router.post("/questions/{question_id}/chat")
@router.post("/questions/{question_id}/chat.json")
async def chat_with_ai(
    question_id: str,
    body: dict,
    current_user: CurrentUser,
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """
    One-off question to the AI. Needs a login and uses the daily AI budget,
    because every call is paid for with the server's Groq key.
    """
    user_id = str(current_user.id)
    budget = RateLimitService(db)
    is_allowed, info = await budget.check_rate_limit(user_id, current_user.timezone)
    if not is_allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error_message": "You have used today's AI requests. Try again after the reset.",
                "reset_at": info["reset_at"],
            },
        )

    # People with their own key have no limit here, so their key pays for the call
    own_key = None
    if current_user.byok_groq_key:
        own_key = get_encryption_service().decrypt_api_key(current_user.byok_groq_key)
        if not own_key:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Your saved Groq key can't be read. Add it again in your profile.",
            )

    try:
        result = await generate_chat_reply(
            question_id=question_id,
            message=body.get("message"),
            question_text=body.get("question_text"),
            db=db,
            api_key=own_key,
        )
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e)
        )

    await budget.consume_budget(
        user_id, result.pop("tokens_used", 0), current_user.timezone
    )
    return result
