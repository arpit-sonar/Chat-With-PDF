from typing import List
from langchain_core.documents import Document
from langchain_community.document_loaders import PyPDFLoader

def load_pdf_with_metadata(file_path: str, source_filename: str) -> List[Document]:
    """Loads a PDF and extracts page-level metadata for traceable citations."""
    loader = PyPDFLoader(file_path)
    raw_docs = loader.load()
    
    for doc in raw_docs:
        doc.metadata["source"] = source_filename
        page_num = doc.metadata.get("page", 0)
        doc.metadata["page_label"] = f"Page {page_num + 1}"
        
    return raw_docs