# Chat With My Notes

A RAG (Retrieval-Augmented Generation) pipeline over your Apple Notes.
Embeddings and the vector database run locally, but answering is done by
Google's Gemini API — the retrieved note excerpts for each question are sent
to Gemini, so this is no longer fully local. Requires a `GEMINI_API_KEY`.

## How it works

1. `export_notes.applescript` exports every note in Notes.app to a Markdown
   file (with title/folder/date metadata) into `~/Documents/NotesExport`.
2. `ingest.py` chunks those notes, embeds each chunk with a local
   `sentence-transformers` model, and stores them in a local Chroma vector
   database (`chroma_db/`, created next to this project).
3. `chat.py` is a command-line chat loop: it embeds your question, retrieves
   the most relevant chunks, and asks a Gemini model to answer using
   only that context — citing which note(s) it used.

## Setup

### 1. Export your notes

Open **Script Editor** on your Mac, paste in `export_notes.applescript`, and
click Run. macOS will ask permission to let it control Notes — allow it.
When it finishes you'll see a dialog confirming how many notes were exported
to `~/Documents/NotesExport`.

(Alternative: `osascript export_notes.applescript` from Terminal.)

Then either point `NOTES_DIR` in `config.py` at that folder directly, or copy
it into this project:

```bash
cp -R ~/Documents/NotesExport ./notes_export
```

### 2. Install Python dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Set your Gemini API key

Get a key from [Google AI Studio](https://aistudio.google.com/apikey), then:

```bash
export GEMINI_API_KEY="..."
```

Add this to your shell profile (`~/.zshrc`) so it persists across sessions.

### 4. Build the index

```bash
python ingest.py
```

Run this again any time you re-export your notes — it's safe to re-run and
will only update chunks that changed. Pass `--prune` to also drop chunks for
notes you've deleted:

```bash
python ingest.py --prune
```

### 5. Ask questions

```bash
python chat.py
```

Type a question, get an answer grounded in your notes, plus the source
note(s) it drew from. Type `exit` to quit.

## Tuning

All the knobs live in `config.py`:

- `CHUNK_SIZE` / `CHUNK_OVERLAP` — how notes are split before embedding.
  800/120 chars works well for typical notes; shrink `CHUNK_SIZE` if your
  notes are mostly short and you want more precise retrieval.
- `EMBED_MODEL` — swap for a larger `sentence-transformers` model (e.g.
  `all-mpnet-base-v2`) for better retrieval quality at the cost of speed.
- `GEMINI_MODEL` — any Gemini model available on your account
  (e.g. `gemini-2.5-flash`, `gemini-2.5-pro`).
- `TOP_K` — how many chunks get passed to the model as context per question.

## Notes on the Apple Notes export

Notes.app doesn't store note bodies as easily-readable text — the export
script uses Notes' own `plaintext` property via AppleScript, which strips
rich formatting (checklists, embedded images, tables) down to plain text.
That's intentional and fine for RAG purposes, but if a note leans heavily on
non-text content, retrieval quality for that note will be limited to
whatever text remains.

## Extending this later

- Swap the CLI in `chat.py` for a small Streamlit app if you want a browser UI.
- Add hybrid search (BM25 + vector) if plain semantic search misses exact
  keyword matches (e.g. names, dates).
- Re-run `export_notes.applescript` + `ingest.py` on a schedule (e.g. a
  `launchd` job) to keep the index fresh as you write new notes.
