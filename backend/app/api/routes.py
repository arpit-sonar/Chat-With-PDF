import os
import shutil
from fastapi import APIRouter, UploadFile, File, HTTPException
from app.api.schemas import AskRequest, AskResponse, UploadResponse
from app.pipeline.orchestrator import rag_pipeline
from app.core.config import settings
from app.utils.logger import logger

router = APIRouter()

@router.get("/health")
def health_check():
    return {"status": "healthy", "service": settings.PROJECT_NAME, "version": settings.VERSION}

@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    temp_path = os.path.join(settings.UPLOAD_DIR, file.filename)
    
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        chunk_count = rag_pipeline.ingest_document(temp_path, file.filename)
        return UploadResponse(
            status="success",
            message=f"Successfully indexed '{file.filename}'",
            chunks_indexed=chunk_count
        )
    except ValueError as ve:
        logger.warning(f"Upload Rejected: {str(ve)}")
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.exception(f"Error during PDF ingestion of '{file.filename}': {str(e)}")
        raise HTTPException(status_code=500, detail=f"Indexing failed: {str(e)}")
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass

@router.post("/ask", response_model=AskResponse)
async def ask_question(request: AskRequest):
    try:
        result = rag_pipeline.query(request.question)
        return AskResponse(
            answer=result["answer"],
            citations=result["citations"],
            confidence_score=result["confidence_score"]
        )
    except Exception as e:
        logger.exception(f"Error during query processing: {request.question}")
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")