"""HTTP API routes for the pharmacy chatbot."""

from __future__ import annotations

from fastapi import APIRouter

from app.chat_service import ChatService
from app.pipeline_client import PipelineClient
from app.schemas import ChatRequest, ChatResponse

router = APIRouter()
_chat = ChatService(PipelineClient())


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "pharmacy-mcp"}


@router.post("/v1/chat", response_model=ChatResponse)
async def post_chat(body: ChatRequest) -> ChatResponse:
    """Natural-language chatbot over read-only pipeline data."""
    return ChatResponse(reply=_chat.handle(body.message))
