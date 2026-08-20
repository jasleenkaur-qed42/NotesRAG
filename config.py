"""Shared configuration for the notes RAG pipeline."""

# Where your exported notes (.md files, from export_notes.applescript) live.
# Point this at the NotesExport folder, or copy/symlink it in here.
NOTES_DIR = "/Users/jasleenkaur/Documents/NotesExport"

# Where the local vector database is persisted.
DB_DIR = "./chroma_db"
COLLECTION_NAME = "notes"

# Local embedding model (downloaded once, then cached, runs on CPU fine).
EMBED_MODEL = "all-MiniLM-L6-v2"

# Chunking
CHUNK_SIZE = 800      # characters per chunk
CHUNK_OVERLAP = 120   # characters of overlap between consecutive chunks

# Generation via Google Gemini (https://ai.google.dev)
#   Requires the GEMINI_API_KEY environment variable to be set.
GEMINI_MODEL = "gemini-2.5-flash"

# How many chunks to retrieve per question
TOP_K = 5
