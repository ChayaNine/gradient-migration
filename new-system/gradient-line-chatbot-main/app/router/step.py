from typing import List
from pydantic import BaseModel
from typing import Optional, List, Tuple, Dict, Any
from fastapi import APIRouter, Depends

from app.models.brand import ChatStep
from app.utils.criteria_logic import CriteriaLogic
from app.services.brand import get_chat_step_service, ChatStepService


router = APIRouter(prefix="/step", tags=["Step"])


@router.get("/", response_model=List[ChatStep])
def list_steps(chat_step_service: ChatStepService = Depends(get_chat_step_service)):
    """List all chat steps."""
    return chat_step_service.list()


@router.post("/", response_model=ChatStep)
def create_step(
    chat_step: ChatStep,
    chat_step_service: ChatStepService = Depends(get_chat_step_service),
):
    """Create a new chat step."""
    return chat_step_service.create(chat_step)


class TestPromptPayload(BaseModel):
    message: str
    prompt: str

@router.post("/test_prompt")
def test_prompt(
    payload: TestPromptPayload,
):
    """Test a prompt with a message."""

    return CriteriaLogic().pass_step_prompt(
        message=payload.message,
        condition_prompt=payload.prompt,
    )