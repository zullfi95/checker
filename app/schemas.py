from pydantic import BaseModel, Field
from typing import Literal, Optional
from datetime import datetime


# --- Входные схемы ---

class TextCheckRequest(BaseModel):
    dialogue_text: str = Field(..., min_length=10, max_length=100000)


# --- Внутренние структуры ---

class ParsedMessage(BaseModel):
    index: int
    role: Literal["operator", "client", "unknown"]
    text: str
    timestamp: Optional[str] = None


class ParsedDialogue(BaseModel):
    messages: list[ParsedMessage]
    raw_text: str


# --- Структуры ответа LLM ---

class Annotation(BaseModel):
    message_index: int
    type: Literal["error", "warning", "info"]
    comment: str
    regulation: str
    criteria: list[str]


class CriterionScore(BaseModel):
    score: float
    details: str


class CheckResultResponse(BaseModel):
    id: str
    created_at: datetime
    input_type: str
    dialogue_type: str
    overall_score: float
    dialogue_preview: str

    messages: list[ParsedMessage]
    annotations: list[Annotation]

    criteria: dict[str, CriterionScore]
    summary: str
    recommendations: list[str]
    regulations_used: list[str]


class CheckResultSummary(BaseModel):
    id: str
    created_at: datetime
    input_type: str
    dialogue_type: str
    overall_score: float
    dialogue_preview: str
    annotation_count: int


class HistoryResponse(BaseModel):
    items: list[CheckResultSummary]
    total: int
    page: int
    per_page: int
