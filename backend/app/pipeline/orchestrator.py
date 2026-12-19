import time
from typing import Dict, Any
from app.utils.logger import logger
from app.pipeline.indexing.loader import load_pdf_with_metadata
from app.pipeline.indexing.chunker import chunk_documents
from app.pipeline.indexing.vector_store import reset_vector_store, get_vector_store
from app.pipeline.retrieval.sparse import bm25_registry
from app.pipeline.retrieval.hybrid import hybrid_retrieve
from app.pipeline.augmentation.reranker import rerank_and_filter
from app.pipeline.augmentation.prompt import build_augmented_prompt
from app.pipeline.generation.generator import generate_grounded_answer

class RAGPipeline:
    """End-to-End Corrective RAG Orchestration Engine."""

    def ingest_document(self, temp_file_path: str, filename: str) -> int:
        """Executes Stage 1: Document Indexing Lifecycle."""
        start_time = time.time()
        logger.info(f"Starting ingestion for file: '{filename}'")
        
        reset_vector_store()
        logger.info("Previous vector store flushed.")
        
        raw_docs = load_pdf_with_metadata(temp_file_path, filename)
        logger.info(f"Extracted {len(raw_docs)} pages from PDF.")
        
        chunks = chunk_documents(raw_docs)

        if not chunks:
            raise ValueError(
                f"The document '{filename}' contains no extractable text. "
                "It may be a scanned image or generated from graphical tools without embedded text."
            )
        
        logger.info(f"Generated {len(chunks)} semantic chunks.")
            
        vector_store = get_vector_store()
        vector_store.add_documents(chunks)
        logger.info("Dense vector embeddings stored in ChromaDB.")
        
        bm25_registry.build_index(chunks)
        logger.info("BM25 lexical index successfully built.")
        
        duration = round(time.time() - start_time, 2)
        logger.info(f"Ingestion completed in {duration}s. Total Chunks: {len(chunks)}")
        return len(chunks)

    def query(self, question: str) -> Dict[str, Any]:
        """Executes Stages 2, 3, & 4: Hybrid Retrieval -> Rerank/Filter -> Generation."""
        total_start = time.time()
        logger.info(f"Received query: '{question}'")

        # Stage 2: Hybrid Retrieval
        retrieval_start = time.time()
        candidates = hybrid_retrieve(question)
        retrieval_time = round(time.time() - retrieval_start, 3)
        logger.info(f"Hybrid retrieval fetched {len(candidates)} unique candidates in {retrieval_time}s.")

        if not candidates:
            logger.warning("No candidates found across Dense & BM25 indices.")
            return {
                "answer": "No relevant documents have been indexed. Please upload a PDF first.",
                "citations": [],
                "confidence_score": 0.0
            }

        # Stage 3: Augmentation & Cross-Encoder Re-ranking
        rerank_start = time.time()
        relevant_docs, confidence = rerank_and_filter(question, candidates)
        rerank_time = round(time.time() - rerank_start, 3)
        logger.info(f"FlashRank reranking finished in {rerank_time}s. Top docs: {len(relevant_docs)} | Confidence: {confidence}")

        # CRAG Fallback Gate
        if not relevant_docs:
            logger.warning(f"Relevance threshold filter dropped all candidates. (Confidence: {confidence})")
            return {
                "answer": "I could not find sufficient information in the document to answer your question with high confidence.",
                "citations": [],
                "confidence_score": confidence
            }

        # Build prompt with page citations
        prompt, citations = build_augmented_prompt(question, relevant_docs)
        logger.info(f"Synthesized prompt with citations: {citations}")

        # Stage 4: Generation
        gen_start = time.time()
        answer = generate_grounded_answer(prompt)
        gen_time = round(time.time() - gen_start, 2)
        total_time = round(time.time() - total_start, 2)
        
        logger.info(f"LLM generation finished in {gen_time}s. Total pipeline time: {total_time}s.")

        return {
            "answer": answer,
            "citations": citations,
            "confidence_score": confidence
        }

rag_pipeline = RAGPipeline()