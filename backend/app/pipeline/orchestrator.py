import os
from typing import Dict, Any
from app.pipeline.indexing.loader import load_pdf_with_metadata
from app.pipeline.indexing.chunker import chunk_documents
from app.pipeline.indexing.vector_store import reset_vector_store, get_vector_store
from app.pipeline.retrieval.sparse import bm25_registry
from app.pipeline.retrieval.hybrid import hybrid_retrieve
from app.pipeline.augmentation.reranker import rerank_and_filter
from app.pipeline.augmentation.prompt import build_augmented_prompt
from app.pipeline.generation.generator import generate_grounded_answer

class RAGPipeline:

    def ingest_document(self, temp_file_path: str, filename: str) -> int:
        reset_vector_store()
        
        raw_docs = load_pdf_with_metadata(temp_file_path, filename)
        
        chunks = chunk_documents(raw_docs)
        
        vector_store = get_vector_store()
        vector_store.add_documents(chunks)
        
        bm25_registry.build_index(chunks)
        
        return len(chunks)

    def query(self, question: str) -> Dict[str, Any]:

        candidates = hybrid_retrieve(question)
        if not candidates:
            return {
                "answer": "No relevant documents have been indexed. Please upload a PDF first.",
                "citations": [],
                "confidence_score": 0.0
            }

        relevant_docs, confidence = rerank_and_filter(question, candidates)
        
        if not relevant_docs:
            return {
                "answer": "I could not find sufficient information in the document to answer your question with confidence.",
                "citations": [],
                "confidence_score": confidence
            }

        prompt, citations = build_augmented_prompt(question, relevant_docs)
        
        answer = generate_grounded_answer(prompt)
        
        return {
            "answer": answer,
            "citations": citations,
            "confidence_score": confidence
        }

rag_pipeline = RAGPipeline()