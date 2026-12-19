from langchain_google_genai import ChatGoogleGenerativeAI
from app.core.config import settings
from app.utils.logger import logger

def extract_text(content) -> str:
    """Extracts text from various content types, ensuring a string output."""
    if isinstance(content, str):
        return content.strip()
    elif isinstance(content, list):
        part = []
        for item in content:
            if isinstance(item, str):
                part.append(item)
            elif isinstance(item, dict) and "text" in item:
                part.append(item["text"])
            else:
                part.append(str(item))
                logger.warning(f"Unexpected item type in list: {type(item)}. Skipping.")
        return " ".join(part).strip()
    return str(content).strip()
    
def get_llm(model_name : str) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=model_name,
        temperature=0.0,
        google_api_key=settings.GOOGLE_API_KEY,
        max_retries = 1,
        timeout = 20,
    )

def generate_grounded_answer(prompt: str) -> str:
    """Calls Gemini LLM with zero temperature for factual grounding."""
    candidate_models = [
        settings.LLM_MODEL,
        "gemini-3.5-flash-lite",
        "gemini-3.7-flash",
        "gemini-3.8-flash",
    ]
    last_error = None
    for model_name in candidate_models:
        try:
            logger.info(f"Generating answer using: '{model_name}'")
            llm = get_llm(model_name)
            response = llm.invoke(prompt)
            if response and response.content is not None:
                clean_text = extract_text(response.content)
                if clean_text:
                    logger.info(f"Model '{model_name}' produced a valid response.")
                    return clean_text
        except Exception as e:
            last_error = e
            logger.warning(f"Model '{model_name}' failed: {str(e)[:100]}. Trying next fallback...")
            
    logger.error(f"All candidate models failed. Last error: {str(last_error)[:100]}")
    return "Error: Unable to generate a grounded answer at this time. Please try again later."  