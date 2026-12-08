from __future__ import annotations

from pydantic import Field
from typing import Optional
from pydantic import BaseModel


class Episode(BaseModel):
    """Schema for an episodic memory — a record of a specific past interaction
    or event (what happened, when, and the context around it)."""

    observation: str = Field(
        ...,
        description="A concise description of the episode or situation that occurred. It will define what happened. "
    )
    thoughts: str = Field(
        ...,
        description="Internal reasoning that led to a good outcome"
    )
    action: str = Field(
        ...,
        description="The action taken to address the situation. It will define what was done to resolve the situation. What the assistant did to resolve the situation."
    )
    result: str = Field(
        ...,
        description="The outcome of the action. It will define what was the result of the action and what to repeat next time."
    )



class UserProfile(BaseModel):
    """Schema for user-profile memory — durable facts and preferences about the
    user (identity, settings, long-standing likes/dislikes)."""

    name: Optional[str] = None,
    age: Optional[int] = None,
    language: Optional[str] = None,
    timezone: Optional[str] = None,
    gender: Optional[str] = None,
    occupation: Optional[str] = None,
    communication_style: Optional[str] = None,
    interests: Optional[str] = None,
    goals: Optional[str] = None,
    expertise_area: Optional[str] = None,
    preferences: Optional[str] = None,
    notes: Optional[str] = None,


class SemanticFact(BaseModel):
    """Schema for a semantic memory — a standalone fact or piece of knowledge
    the agent has learned, independent of when it was learned."""

    category: str
    fact: str
    context: str = ""



class ProceduralBehaviour(BaseModel):
    """Schema for procedural memory — learned how-to knowledge: rules, routines,
    or behaviours the agent should follow when performing tasks."""

    rules: str= Field(
        ..., 
        description= "Concise system-level behaviour rules learned from successful past iterpretations"
    )

