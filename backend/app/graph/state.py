from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, computed_field, field_validator, model_validator


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ChatMessage(BaseModel):
    role: MessageRole
    content: str
    tool_call_id: Optional[str] = None
    tool_name: Optional[str] = None
    # Store tool_calls for assistant messages that invoke tools
    tool_calls: Optional[List[Dict[str, Any]]] = None


class ToolCall(BaseModel):
    call_id: str
    name: str
    arguments: Dict[str, Any]


class ToolResult(BaseModel):
    call_id: str
    success: bool = True
    content: Any = None
    error: Optional[str] = None


class SlotState(BaseModel):
    origin: Optional[str] = None
    destination: Optional[str] = None
    origin_id: Optional[str] = None
    destination_id: Optional[str] = None
    departure_date: Optional[date] = None
    return_date: Optional[date] = None
    adults: int = 1
    children: int = 0
    infants: int = 0
    travel_class: Optional[str] = None


class ConversationMetadata(BaseModel):
    conversation_id: str
    user_id: Optional[str] = None
    locale: Optional[str] = None
    currency: Optional[str] = None
    timezone: Optional[str] = Field(
        default=None,
        description="IANA timezone string (e.g., 'America/Los_Angeles', 'Europe/London')",
    )
    channel: str = "web"
    title: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ConversationCheckpoint(BaseModel):
    metadata: ConversationMetadata
    slots: SlotState = Field(default_factory=SlotState)
    messages: List[ChatMessage] = Field(default_factory=list)
    pending_tool_calls: List[ToolCall] = Field(default_factory=list)
    tool_results: List[ToolResult] = Field(default_factory=list)


def initial_checkpoint(conversation_id: str, user_id: Optional[str] = None) -> ConversationCheckpoint:
    return ConversationCheckpoint(
        metadata=ConversationMetadata(conversation_id=conversation_id, user_id=user_id),
        slots=SlotState(),
        messages=[],
        pending_tool_calls=[],
        tool_results=[],
    )

