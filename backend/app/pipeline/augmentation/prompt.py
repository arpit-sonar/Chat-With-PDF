from typing import List, Tuple
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate

SYSTEM_TEMPLATE = """You are an authoritative, truth-focused AI research assistant analyzing official documents.

CRITICAL INSTRUCTIONS:
1. Answer the question STRICTLY using the context snippets provided.
2. Every factual claim MUST cite its source page using the bracketed page tag (e.g. [Page 2]).
3. If the context does not contain sufficient facts to answer, state:
   "I cannot find this information in the uploaded document."
4. Never assume, extrapolate, or bring in external knowledge."""

HUMAN_TEMPLATE = """--- CONTEXT START ---
{context}
--- CONTEXT END ---

User Question: {question}

Grounded Answer:"""

rag_prompt_template = ChatPromptTemplate.from_messages([
    SystemMessagePromptTemplate.from_template(SYSTEM_TEMPLATE),
    HumanMessagePromptTemplate.from_template(HUMAN_TEMPLATE),
])

def format_context_and_citations(documents: List[Document]) -> Tuple[str, List[str]]:
    """Formats context blocks with page-level metadata and aggregates citations."""
    context_blocks = []
    citations = set()
    
    for doc in documents:
        page_label = doc.metadata.get("page_label", "Unknown Page")
        source = doc.metadata.get("source", "Document")
        citations.add(f"{source} ({page_label})")
        context_blocks.append(f"[{page_label}]\n{doc.page_content}")
        
    formatted_context = "\n\n".join(context_blocks)
    return formatted_context, sorted(list(citations))