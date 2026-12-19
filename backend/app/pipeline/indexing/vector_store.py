from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from app.core.config import settings
from app.utils.logger import logger

def get_embedding_model() -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        google_api_key=settings.GOOGLE_API_KEY
    )

def get_vector_store() -> Chroma:
    return Chroma(
        collection_name="pdf_documents",
        persist_directory=settings.CHROMA_PERSIST_DIR,
        embedding_function=get_embedding_model()
    )

def reset_vector_store():
    """Wipes collection data safely without triggering Windows file-lock errors."""
    try:
        store = get_vector_store()
        store.delete_collection()
        logger.info("ChromaDB collection successfully cleared.")
    except Exception as e:
        logger.info(f"Vector store reset note: {e}")