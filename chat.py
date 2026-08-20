"""Ask questions across your notes.

Retrieves the most relevant chunks from the local Chroma collection, then
asks a Gemini model to answer using only that context, citing which
note(s) it drew from.

Usage:
    python chat.py
"""

import sys

import chromadb
from google import genai
from google.genai import types
from rich.console import Console
from rich.markdown import Markdown

from config import DB_DIR, COLLECTION_NAME, EMBED_MODEL, GEMINI_MODEL, TOP_K

console = Console()

SYSTEM_PROMPT = (
    "You are a helpful assistant answering questions about the user's personal "
    "notes. Answer ONLY using the provided context. If the context doesn't "
    "contain the answer, say so plainly instead of guessing. Keep answers "
    "concise, and mention which note(s) the information came from."
)


def build_context(results):
    docs = results["documents"][0]
    metas = results["metadatas"][0]
    blocks = []
    for doc, meta in zip(docs, metas):
        header = f"[Note: {meta.get('title', 'Untitled')} | Folder: {meta.get('folder', '')}]"
        blocks.append(f"{header}\n{doc}")
    return "\n\n---\n\n".join(blocks), metas


def main():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        console.print("[red]sentence-transformers not installed.[/red] Run: pip install -r requirements.txt")
        sys.exit(1)

    gemini_client = genai.Client()

    client = chromadb.PersistentClient(path=DB_DIR)
    try:
        collection = client.get_collection(COLLECTION_NAME)
    except Exception:
        console.print(
            f"[red]No collection '{COLLECTION_NAME}' found in {DB_DIR}.[/red] "
            "Run `python ingest.py` first."
        )
        sys.exit(1)

    if collection.count() == 0:
        console.print("[yellow]The collection is empty. Run `python ingest.py` first.[/yellow]")
        sys.exit(0)

    console.print(f"Loading embedding model ({EMBED_MODEL})...")
    embed_model = SentenceTransformer(EMBED_MODEL)

    console.print(
        f"[bold green]Ready.[/bold green] {collection.count()} chunks indexed. "
        "Ask a question about your notes (or 'exit' to quit).\n"
    )

    while True:
        try:
            question = console.input("[bold cyan]You:[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not question:
            continue
        if question.lower() in {"exit", "quit", "q"}:
            break

        query_embedding = embed_model.encode([question]).tolist()
        results = collection.query(query_embeddings=query_embedding, n_results=TOP_K)

        if not results["documents"][0]:
            console.print("[yellow]No relevant notes found.[/yellow]\n")
            continue

        context, metas = build_context(results)
        prompt = (
            f"Context from the user's notes:\n\n{context}\n\n"
            f"Question: {question}\n\nAnswer:"
        )

        try:
            response = gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
            )
            answer = response.text
        except Exception as e:
            console.print(
                f"[red]Couldn't reach Gemini ({e}).[/red] "
                "Make sure GEMINI_API_KEY is set in your environment."
            )
            continue

        console.print("\n[bold magenta]Assistant:[/bold magenta]")
        console.print(Markdown(answer))

        sources = sorted({f"{m.get('title', 'Untitled')} ({m.get('folder', '')})" for m in metas})
        console.print("\n[dim]Sources: " + "; ".join(sources) + "[/dim]\n")


if __name__ == "__main__":
    main()
