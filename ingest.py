"""Walk the exported notes folder, chunk each note, embed the chunks with a
local sentence-transformers model, and upsert them into a local persistent
Chroma collection.

Usage:
    python ingest.py

Re-running is safe: chunk IDs are derived from (file path, chunk index),
so re-ingesting the same file updates its chunks instead of duplicating them.
Delete a note file and re-run with --prune to also remove stale chunks.
"""

import argparse
import hashlib
import os
import sys

import frontmatter
from rich.console import Console
from rich.progress import track
from sentence_transformers import SentenceTransformer
import chromadb

from config import NOTES_DIR, DB_DIR, COLLECTION_NAME, EMBED_MODEL, TOP_K  # noqa: F401
from chunking import chunk_text

console = Console()


def find_note_files(root):
    paths = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            if fn.lower().endswith((".md", ".txt")):
                paths.append(os.path.join(dirpath, fn))
    return sorted(paths)


def stable_id(path, idx):
    h = hashlib.sha1(path.encode("utf-8")).hexdigest()[:16]
    return f"{h}-{idx}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--notes-dir", default=NOTES_DIR, help="Folder of exported .md/.txt notes"
    )
    parser.add_argument("--prune", action="store_true", help="Remove chunks for files that no longer exist")
    args = parser.parse_args()

    if not os.path.isdir(args.notes_dir):
        console.print(
            f"[red]Notes folder not found:[/red] {args.notes_dir}\n"
            "Run export_notes.applescript on your Mac first, then point "
            "NOTES_DIR (in config.py) at the exported folder, or copy it in here."
        )
        sys.exit(1)

    note_files = find_note_files(args.notes_dir)
    if not note_files:
        console.print(f"[yellow]No .md/.txt files found under {args.notes_dir}[/yellow]")
        sys.exit(0)

    console.print(f"Found [bold]{len(note_files)}[/bold] note files. Loading embedding model...")
    model = SentenceTransformer(EMBED_MODEL)

    client = chromadb.PersistentClient(path=DB_DIR)
    collection = client.get_or_create_collection(COLLECTION_NAME)

    seen_ids_prefixes = set()
    total_chunks = 0

    for path in track(note_files, description="Ingesting notes..."):
        try:
            post = frontmatter.load(path)
            title = post.get("title", os.path.basename(path))
            folder = post.get("folder", "")
            created = str(post.get("created", ""))
            modified = str(post.get("modified", ""))
            body = post.content
        except Exception:
            # Not every file will have valid frontmatter (e.g. plain .txt) -
            # fall back to treating the whole file as body text.
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                body = f.read()
            title = os.path.splitext(os.path.basename(path))[0]
            folder = os.path.basename(os.path.dirname(path))
            created = modified = ""

        chunks = chunk_text(body)
        if not chunks:
            continue

        h = hashlib.sha1(path.encode("utf-8")).hexdigest()[:16]
        seen_ids_prefixes.add(h)

        ids = [stable_id(path, i) for i in range(len(chunks))]
        metadatas = [
            {
                "title": title,
                "folder": folder,
                "created": created,
                "modified": modified,
                "source_path": path,
                "chunk_index": i,
            }
            for i in range(len(chunks))
        ]
        embeddings = model.encode(chunks, show_progress_bar=False).tolist()

        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas,
        )
        total_chunks += len(chunks)

    if args.prune:
        existing = collection.get(include=["metadatas"])
        stale_ids = [
            _id
            for _id, meta in zip(existing["ids"], existing["metadatas"])
            if hashlib.sha1(meta["source_path"].encode("utf-8")).hexdigest()[:16]
            not in seen_ids_prefixes
        ]
        if stale_ids:
            collection.delete(ids=stale_ids)
            console.print(f"Pruned [bold]{len(stale_ids)}[/bold] stale chunks.")

    console.print(
        f"[green]Done.[/green] Ingested {total_chunks} chunks from {len(note_files)} notes "
        f"into '{COLLECTION_NAME}' at {DB_DIR}."
    )


if __name__ == "__main__":
    main()
