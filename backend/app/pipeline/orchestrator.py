import time
from typing import Dict, Any
from app.utils.logger import logger
from app.pipeline.indexing.loader import load_pdf_with_metadata
from app.pipeline.indexing.chunker import chunk_documents
from app.pipeline.indexing.vector_store import reset_vector_store, get_vector_store
from app.pipeline.retrieval.sparse import bm25_registry
from app.pipeline.retrieval.hybrid import hybrid_retrieve
from app.pipeline.augmentation.reranker import rerank_and_filter
from app.pipeline.augmentation.prompt import format_context_and_citations
from app.pipeline.generation.generator import generate_grounded_answer

class RAGPipeline:
    """End-to-End Corrective RAG Orchestration Engine."""

    def ingest_document(self, temp_file_path: str, filename: str) -> int:
        start_time = time.time()
        logger.info(f"Starting ingestion for file: '{filename}'")

        reset_vector_store()
        raw_docs = load_pdf_with_metadata(temp_file_path, filename)
        logger.info(f"Extracted {len(raw_docs)} pages from PDF.")

        chunks = chunk_documents(raw_docs)
        if not chunks:
            raise ValueError(
                f"The document '{filename}' contains no extractable text. "
                "It may be a scanned image or generated without embedded text."
            )

        logger.info(f"Generated {len(chunks)} semantic chunks.")

        vector_store = get_vector_store()
        vector_store.add_documents(chunks)
        bm25_registry.build_index(chunks)

        duration = round(time.time() - start_time, 2)
        logger.info(f"Ingestion completed in {duration}s. Total Chunks: {len(chunks)}")
        return len(chunks)

    def query(self, question: str) -> Dict[str, Any]:
        total_start = time.time()
        logger.info(f"Received query: '{question}'")

        retrieval_start = time.time()
        candidates = hybrid_retrieve(question)
        logger.info(f"Hybrid retrieval fetched {len(candidates)} candidates in {round(time.time() - retrieval_start, 3)}s.")

        if not candidates:
            return {
                "answer": "No relevant documents have been indexed. Please upload a PDF first.",
                "citations": [],
                "confidence_score": 0.0
            }

        # Augmentation & Cross-Encoder Re-ranking
        rerank_start = time.time()
        relevant_docs, confidence = rerank_and_filter(question, candidates)
        logger.info(f"FlashRank reranking finished in {round(time.time() - rerank_start, 3)}s. Top docs: {len(relevant_docs)} | Confidence: {confidence}")

        # CRAG Fallback Gate
        if not relevant_docs:
            return {
                "answer": "I could not find sufficient information in the document to answer your question with high confidence.",
                "citations": [],
                "confidence_score": confidence
            }

        # Format Context & Page Citations
        context_text, citations = format_context_and_citations(relevant_docs)

        # LCEL Generation Chain
        gen_start = time.time()
        answer = generate_grounded_answer(context=context_text, question=question)
        logger.info(f"LCEL Generation finished in {round(time.time() - gen_start, 2)}s. Total latency: {round(time.time() - total_start, 2)}s.")

        return {
            "answer": answer,
            "citations": citations,
            "confidence_score": confidence
        }

rag_pipeline = RAGPipeline()