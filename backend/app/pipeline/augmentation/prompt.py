from typing import List, Tuple
from langchain_core.documents import Document

SYSTEM_PROMPT_TEMPLATE = """You are a precise, truth-focused AI assistant analyzing an official document.

Answer the user's question STRICTLY using the context snippets provided below.
Rules:
1. Every claim you make must cite its source page using the bracketed page tag (e.g., [Page 2]).
2. If the context does not contain sufficient evidence to answer, state clearly: "I cannot find this information in the uploaded document."
3. Never extrapolate, hallucinate, or assume facts not explicitly stated.

--- CONTEXT START ---
{context}
--- CONTEXT END ---

Question: {question}

Grounded Answer:"""

def build_augmented_prompt(question: str, context_docs: List[Document]) -> Tuple[str, List[str]]:
    context_blocks = []
    citations = set()
    
    for doc in context_docs:
        page_label = doc.metadata.get("page_label", "Unknown Page")
        source = doc.metadata.get("source", "Document")
        citations.add(f"{source} ({page_label})")
        context_blocks.append(f"[{page_label}]\n{doc.page_content}")
        
    formatted_context = "\n\n".join(context_blocks)
    prompt = SYSTEM_PROMPT_TEMPLATE.format(context=formatted_context, question=question)
    return prompt, sorted(list(citations))