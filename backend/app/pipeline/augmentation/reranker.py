from typing import List, Tuple
from langchain_core.documents import Document
from flashrank import Ranker, RerankRequest
from app.core.config import settings

ranker = Ranker(model_name=settings.RERANKER_MODEL, cache_dir="/tmp/flashrank")

def rerank_and_filter(query: str, documents: List[Document]) -> Tuple[List[Document], float]:
    """Re-ranks retrieved candidates using a Cross-Encoder and filters low-confidence noise."""
    if not documents:
        return [], 0.0

    passages = [
        {"id": idx, "text": doc.page_content, "meta": doc.metadata}
        for idx, doc in enumerate(documents)
    ]
    
    rerank_req = RerankRequest(query=query, passages=passages)
    reranked_results = ranker.rerank(rerank_req)
    
    filtered_docs: List[Document] = []
    scores: List[float] = []
    
    for item in reranked_results[:settings.TOP_N_RERANK]:
        score = item["score"]
        if score >= settings.RELEVANCE_THRESHOLD:
            doc = Document(page_content=item["text"], metadata=item["meta"])
            filtered_docs.append(doc)
            scores.append(score)
            
    avg_confidence = round(sum(scores) / len(scores), 2) if scores else 0.0
    return filtered_docs, avg_confidence