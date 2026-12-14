from datetime import datetime
from pydantic import BaseModel, Field, field_validator
from typing import Literal


def _non_blank_title(value: str) -> str:
    title = value.strip()
    if not title:
        raise ValueError("Title cannot be empty.")
    return title


class LoginRequest(BaseModel):
    user_id: str = Field(..., description="The unique identifier of the user.")
    display_name: str | None = Field(
        default=None, description="The display name of the user (optional)."
    )


class UserResponse(BaseModel):
    user_id: str = Field(..., description="The unique identifier")
    display_name: str = Field(..., description="The display name of the user.")


class ThreadCreate(BaseModel):
    title: str = Field("New Thread", description="The title of the new thread.")

    _validate_title = field_validator("title")(_non_blank_title)


class ThreadUpdate(BaseModel):
    title: str = Field(..., description="The new title of the thread.")

    _validate_title = field_validator("title")(_non_blank_title)


class ThreadResponse(BaseModel):
    thread_id: str = Field(..., description="The unique identifier of the thread.")
    title: str = Field(..., description="The title of the thread.")
    created_at: datetime = Field(..., description="The timestamp when the thread was created.")
    updated_at: datetime = Field(..., description="The timestamp when the thread was last updated.")


class ChatRequest(BaseModel):
    message: str = Field(..., description="The message content to be sent in the chat.")

class MessageItem(BaseModel):
    role: Literal["user", "assistant"] = Field(..., description="The role of the message sender.")
    content: str | list[dict] = Field(..., description="The content of the message, which can be a string or a list of dictionaries.")

   
class MessageResponse(BaseModel):
    thread_id: str = Field(..., description="The unique identifier of the thread.")
    messages: list[MessageItem]


class ChatResponse(BaseModel):
    reply: str = Field(..., description="The assistant's reply message.")
    thread_id: str = Field(..., description="The unique identifier of the thread.")
    

class CompactionSummaryResponse(BaseModel):
    thread_id: str = Field(..., description="The unique identifier of the thread.")
    has_compaction: bool = Field(..., description="Whether an auto-compaction summary exists.")
    summary: str | None = Field(None, description="The latest auto-compaction summary, if any.")


class CompactThreadResult(BaseModel):
    thread_id: str = Field(..., description="The unique identifier of the thread.")
    compacted: bool = Field(..., description="Whether history was actually compacted.")
    trigger: str = Field(..., description="What triggered the compaction (e.g. 'manual').")
    messages_before: int = Field(..., description="Checkpoint message count before compaction.")
    messages_after: int = Field(..., description="Checkpoint message count after compaction.")
    summary_preview: str = Field("", description="A short preview of the compaction summary.")
    summary: str = Field("", description="The full compaction summary.")
    detail: str = Field("", description="Human-readable status when nothing was compacted.")


class MemoryListResponse(BaseModel):
    semantic: list[dict] = Field(..., description="A list of semantic memory entries.")
    episodic: list[dict] = Field(..., description="A list of episodic memory entries.")
    profile: list[dict] = Field(..., description="A dictionary containing profile information.")
    procedural: list[dict] = Field(..., description="A list of procedural memory entries.")

