from typing import Literal, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    site: Optional[str] = Field(default=None, max_length=64)
    specialty: Optional[str] = Field(default=None, max_length=64)
    as_of: Optional[str] = Field(default=None, description="Version cutoff date YYYY-MM-DD")


class Citation(BaseModel):
    doc_id: str
    title: str
    version: str
    status: str
    effective_date: str
    clause_no: str
    heading: str = ""
    content: str
    quote: str
    score: float


class AskResponse(BaseModel):
    trace_id: str
    answer: str
    mode: Literal["llm", "extractive", "refusal"]
    citations: list[Citation] = []
    top_score: float = 0
    latency_ms: float = 0
    disclaimer: str
    suggestions: list[str] = []


class FeedbackRequest(BaseModel):
    rating: Literal["helpful", "unhelpful"]
    comment: str = Field(default="", max_length=500)


class DocumentCreate(BaseModel):
    doc_id: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    doc_type: str = "企业制度"
    version: str = "1.0"
    effective_date: str
    expiry_date: Optional[str] = None
    status: Literal["effective", "draft", "abolished"] = "effective"
    specialty: str = "综合"
    sites: str = ""
    source: str = "手动录入"
    content: str = Field(min_length=5)


class EvalRunRequest(BaseModel):
    as_of: Optional[str] = None
