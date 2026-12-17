from langchain_google_genai import ChatGoogleGenerativeAI
from app.core.config import settings

def get_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=settings.LLM_MODEL,
        temperature=0.0,
        google_api_key=settings.GOOGLE_API_KEY
    )

def generate_grounded_answer(prompt: str) -> str:
    """Calls Gemini LLM with zero temperature for factual grounding."""
    llm = get_llm()
    response = llm.invoke(prompt)
    return response.content.strip()