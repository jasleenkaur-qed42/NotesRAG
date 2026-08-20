"""Simple paragraph-aware text chunker.

No external dependency needed: splits on blank lines first (paragraphs),
then packs paragraphs into chunks up to CHUNK_SIZE characters, and finally
falls back to a hard split with overlap for any single paragraph that is
still too long on its own (e.g. a long pasted block of text).
"""

from config import CHUNK_SIZE, CHUNK_OVERLAP


def _split_long_paragraph(paragraph, size, overlap):
    chunks = []
    start = 0
    n = len(paragraph)
    while start < n:
        end = min(start + size, n)
        chunks.append(paragraph[start:end])
        if end == n:
            break
        start = end - overlap
    return chunks


def chunk_text(text, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    text = text.strip()
    if not text:
        return []

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = [text]

    chunks = []
    current = ""

    for para in paragraphs:
        if len(para) > size:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_long_paragraph(para, size, overlap))
            continue

        candidate = (current + "\n\n" + para) if current else para
        if len(candidate) <= size:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = para

    if current:
        chunks.append(current)

    # Short notes (a single small paragraph) just become one chunk, which
    # is exactly what we want -- no need to force a minimum chunk count.
    return chunks
