from typing import List
from langchain_core.documents import Document
from app.pipeline.indexing.vector_store import get_vector_store
from app.pipeline.retrieval.sparse import bm25_registry
from app.core.config import settings

def hybrid_retrieve(query: str) -> List[Document]:
    """Combines Dense Vector Similarity Search with BM25 Keyword Search."""
    vector_store = get_vector_store()
    
    dense_results = vector_store.similarity_search(query, k=settings.TOP_K_RETRIEVAL)
    
    sparse_results = bm25_registry.search(query)
    
    seen_texts = set()
    combined_docs: List[Document] = []
    
    for doc in dense_results + sparse_results:
        content_hash = hash(doc.page_content.strip())
        if content_hash not in seen_texts:
            seen_texts.add(content_hash)
            combined_docs.append(doc)
            
    return combined_docs