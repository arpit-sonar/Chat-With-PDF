import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Settings:
    PROJECT_NAME: str = "Enterprise Corrective RAG"
    VERSION: str = "2.0.0"
    
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "")

    ALLOWED_ORIGINS: list = [
        origin.strip()
        for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
        if origin.strip()
    ]
    
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    CHROMA_PERSIST_DIR: str = str(BASE_DIR / "chroma_db")
    UPLOAD_DIR: str = str(BASE_DIR / "uploaded_docs")
    
    CHUNK_SIZE: int = 600
    CHUNK_OVERLAP: int = 80
    
    TOP_K_RETRIEVAL: int = 8
    TOP_N_RERANK: int = 3
    RELEVANCE_THRESHOLD: float = 0.25
    
    EMBEDDING_MODEL: str = "models/gemini-embedding-2"
    LLM_MODEL: str = "gemini-3.1-flash-lite"
    RERANKER_MODEL: str = "ms-marco-TinyBERT-L-2-v2"

settings = Settings()