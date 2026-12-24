"""Answer questions about a stored document from its most similar chunks."""

from groq import APIError

import config
import groq_client
from client import CppClient

MAX_ANSWER_TOKENS = 1024


def ask_question(
    query: str, doc_id: str, client: CppClient, top_k: int = 5
) -> tuple[str, list[int]]:
    """Return the answer and the pages it is based on."""
    print("   Searching relevant chunks...")
    chunks = client.search(query=query, top_k=top_k, doc_id=doc_id)
    if not chunks:
        return "No relevant content found. Please rephrase your question.", []

    print("   Generating answer...")
    try:
        response = groq_client.ask(
            config.GROQ_MODEL_QA, _build_prompt(query, chunks), MAX_ANSWER_TOKENS
        )
        answer = response.choices[0].message.content.strip()
    except APIError as error:
        answer = f"API error: {error}"
    return answer, _source_pages(chunks)


def rag_loop(doc_id: str, filename: str, client: CppClient):
    """Ask for questions until the user quits."""
    print("\n" + "=" * 60)
    print("   RAG QA Mode")
    print(f"   Document: {filename}")
    print("   Type 'q' to quit")
    print("=" * 60)

    while True:
        try:
            query = input("\n   Question: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if query.lower() in ("q", "quit"):
            break
        if query:
            _print_answer(query, doc_id, client)

    print("\n   Exiting RAG QA mode.")


def _print_answer(query: str, doc_id: str, client: CppClient):
    try:
        answer, pages = ask_question(query, doc_id, client)
    except (OSError, RuntimeError) as error:
        print(f"\n   Search failed: {error}")
        return
    print(f"\n   Answer:\n   {answer}")
    if pages:
        print(f"\n   Source pages: {', '.join(map(str, pages))}")


def _build_prompt(query: str, chunks: list[dict]) -> str:
    """Use the translation of a chunk if there is one (claude.md, section 5)."""
    context = "\n\n".join(
        chunk.get("metadata", {}).get("translated_text", chunk.get("text", ""))
        for chunk in chunks
    )
    return (
        "Answer the question based only on the provided context.\n"
        "If the answer is not in the context, say \"I don't know.\"\n\n"
        f"Context:\n{context}\n\n"
        f"Question: {query}"
    )


def _source_pages(chunks: list[dict]) -> list[int]:
    pages = {
        chunk.get("metadata", {}).get(key)
        for chunk in chunks
        for key in ("page_start", "page_end")
    }
    return sorted(int(page) for page in pages if page is not None)
