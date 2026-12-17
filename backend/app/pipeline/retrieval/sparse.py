from typing import List, Optional
from langchain_core.documents import Document
from langchain_community.retrievers import BM25Retriever

class BM25IndexRegistry:
    """In-memory sparse keyword retriever registry."""
    def __init__(self):
        self.retriever: Optional[BM25Retriever] = None

    def build_index(self, chunks: List[Document], k: int = 8):
        if chunks:
            self.retriever = BM25Retriever.from_documents(chunks)
            self.retriever.k = k
        else:
            self.retriever = None

    def search(self, query: str) -> List[Document]:
        if not self.retriever:
            return []
        return self.retriever.invoke(query)

bm25_registry = BM25IndexRegistry()