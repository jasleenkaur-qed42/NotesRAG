import chromadb

from fastapi import FastAPI
from pydantic import BaseModel
from google import genai
from google.genai import types
from sentence_transformers import SentenceTransformer

from config import (
    DB_DIR,
    COLLECTION_NAME,
    EMBED_MODEL,
    GEMINI_MODEL,
    TOP_K,
)


app = FastAPI()


SYSTEM_PROMPT = (
    "You are a helpful assistant answering questions about the user's personal "
    "notes. Answer ONLY using the provided context. If the context doesn't "
    "contain the answer, say so plainly instead of guessing. Keep answers "
    "concise, and mention which note(s) the information came from."
)


class QuestionRequest(BaseModel):
    question: str


def build_context(results):
    docs = results["documents"][0]
    metas = results["metadatas"][0]

    blocks = []

    for doc, meta in zip(docs, metas):
        header = (
            f"[Note: {meta.get('title', 'Untitled')} | "
            f"Folder: {meta.get('folder', '')}]"
        )

        blocks.append(f"{header}\n{doc}")

    return "\n\n---\n\n".join(blocks), metas


# Load these once when the server starts.
gemini_client = genai.Client()

chroma_client = chromadb.PersistentClient(path=DB_DIR)
collection = chroma_client.get_collection(COLLECTION_NAME)

embed_model = SentenceTransformer(EMBED_MODEL)


def ask_notes(question: str):
    query_embedding = embed_model.encode([question]).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=TOP_K,
    )

    if not results["documents"][0]:
        return {
            "answer": "No relevant notes found.",
            "sources": [],
        }

    context, metas = build_context(results)

    prompt = (
        f"Context from the user's notes:\n\n{context}\n\n"
        f"Question: {question}\n\nAnswer:"
    )

    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
        ),
    )

    sources = sorted({
        f"{meta.get('title', 'Untitled')} "
        f"({meta.get('folder', '')})"
        for meta in metas
    })

    return {
        "answer": response.text,
        "sources": sources,
    }


@app.get("/")
def root():
    return {"message": "Notes API is running"}


@app.post("/ask")
def ask(request: QuestionRequest):
    return ask_notes(request.question)