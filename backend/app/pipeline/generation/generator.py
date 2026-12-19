from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.output_parsers import StrOutputParser
from app.core.config import settings
from app.pipeline.augmentation.prompt import rag_prompt_template
from app.utils.logger import logger


def build_resilient_llm() -> ChatGoogleGenerativeAI:
    """
    Constructs a primary Gemini model backed by a declarative fallback chain
    for high availability during API load spikes.
    """
    primary = ChatGoogleGenerativeAI(
        model=settings.LLM_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        request_timeout=30,
    )
    
    fallback_models = ["gemini-3.5-flash-lite", "gemini-3.7-flash", "gemini-3.8-flash"]
    fallbacks = [
        ChatGoogleGenerativeAI(
            model=m,
            google_api_key=settings.GOOGLE_API_KEY,
            request_timeout=30,
        )
        for m in fallback_models
    ]
    
    return primary.with_fallbacks(fallbacks)


# Build the LCEL Chain using the pipe (|) operator:
# ChatPromptTemplate -> Resilient ChatModel -> StrOutputParser
llm_with_fallbacks = build_resilient_llm()
output_parser = StrOutputParser()

# The complete generation chain
generation_chain = rag_prompt_template | llm_with_fallbacks | output_parser


def generate_grounded_answer(context: str, question: str) -> str:
    """
    Executes the LCEL chain. 
    StrOutputParser automatically unpacks text from strings, lists, or message chunks.
    """
    try:
        logger.info("Executing LCEL generation chain (Prompt -> LLM -> StrOutputParser)...")
        answer = generation_chain.invoke({
            "context": context,
            "question": question
        })
        return answer.strip()
    except Exception as e:
        logger.error(f"LCEL Chain invocation failed: {e}")
        return "Error: Unable to generate a response at this time. Please try again."