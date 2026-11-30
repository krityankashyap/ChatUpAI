from datetime import datetime
from pydantic import BaseModel, Field
from typing import Literal


class LoginRequest(BaseModel):
    user_id: str = Field(..., description="The unique identifier of the user.")
    display_name: str = Field(..., description="The display name of the user.")


class UserResponse(BaseModel):
    user_id: str = Field(..., description="The unique identifier")
    display_name: str = Field(..., description="The display name of the user.")


class ThreadCreate(BaseModel):
    title: str = Field("New Thread", description="The title of the new thread.")


class ThreadUpdate(BaseModel):
    title: str = Field(..., description="The new title of the thread.")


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
    message_id: str = Field(..., description="The unique identifier of the chat message.")
    thread_id: str = Field(..., description="The unique identifier of the thread.")
    

class MemoryListResponse(BaseModel):
    semantic: list[dict] = Field(..., description="A list of semantic memory entries.")
    episodic: list[dict] = Field(..., description="A list of episodic memory entries.")
    profile: list[dict] = Field(..., description="A dictionary containing profile information.")
    procedural: list[dict] = Field(..., description="A list of procedural memory entries.")

