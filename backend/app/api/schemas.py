from pydantic import BaseModel, Field
from typing import List

class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, example="What are the key terms in section 4?")

class AskResponse(BaseModel):
    answer: str
    citations: List[str] = []
    confidence_score: float = 0.0

class UploadResponse(BaseModel):
    status: str
    message: str
    chunks_indexed: int