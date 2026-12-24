"""Read PDF and text files and split them into chunks for translation."""

import hashlib
from pathlib import Path

import nltk
import pdfplumber
from nltk.tokenize import sent_tokenize

from config import CHUNK_OVERLAP_SENTENCES, CHUNK_TOKEN_SIZE

# Pages with less text are treated as empty: usually scans or images.
MIN_PAGE_CHARS = 50

try:
    nltk.data.find("tokenizers/punkt_tab")
except LookupError:
    nltk.download("punkt_tab", quiet=True)


def extract_text_from_pdf(pdf_path: Path) -> list[dict]:
    """Return one {"page": int, "text": str} per page."""
    print(f"\n   Extracting text from: {pdf_path.name}")
    pages = []
    pages_with_images = []

    with pdfplumber.open(pdf_path) as pdf:
        for number, page in enumerate(pdf.pages, 1):
            pages.append({"page": number, "text": page.extract_text() or ""})
            if page.images:
                pages_with_images.append(number)
            print(f"   Page {number}/{len(pdf.pages)} extracted")

    empty_pages = [page["page"] for page in pages if _is_empty(page)]
    if pages_with_images:
        print(f"\n   Pages with images: {pages_with_images} (skipped, text only!)")
    if empty_pages:
        print(f"\n   Empty pages: {empty_pages} (may be image-based or scanned)")
    print(f"   Total characters extracted: {sum(len(page['text']) for page in pages):,}")
    return pages


def extract_text_from_txt(txt_path: Path) -> str:
    print(f"\n   Reading text from: {txt_path.name}")
    text = txt_path.read_text(encoding="utf-8")
    print(f"   Total characters read: {len(text):,}")
    return text


def generate_doc_id(filename: str) -> str:
    """The same file name always gives the same ID, so a second run replaces the first."""
    return "doc_" + hashlib.md5(filename.encode()).hexdigest()[:8]


def estimate_tokens(text: str) -> int:
    """About one token per 0.75 words."""
    return int(len(text.split()) / 0.75)


def split_into_chunks(pages: list[dict], filename: str = "") -> list[dict]:
    """
    Split pages into chunks of about CHUNK_TOKEN_SIZE tokens (claude.md, section 4).

    Sentences are never cut, and each chunk repeats the last sentences of the
    one before, so that the translation keeps its context.
    """
    groups = _group_sentences(_sentences_with_pages(pages))
    if not groups:
        print("   No text to chunk.")
        return []

    chunks = [
        _describe_chunk(group, filename, index, len(groups))
        for index, group in enumerate(groups)
    ]
    print(f"   Split into {len(chunks)} chunks (sentence-boundary aware)")
    return chunks


def _is_empty(page: dict) -> bool:
    return len(page["text"].strip()) < MIN_PAGE_CHARS


def _sentences_with_pages(pages: list[dict]) -> list[tuple[str, int]]:
    """Split by paragraph first, then by sentence. Empty pages are left out."""
    return [
        (sentence.strip(), page["page"])
        for page in pages
        if not _is_empty(page)
        for paragraph in page["text"].split("\n\n")
        for sentence in sent_tokenize(paragraph.strip())
        if sentence.strip()
    ]


def _count_tokens(sentences: list[tuple[str, int]]) -> int:
    return sum(estimate_tokens(text) for text, _ in sentences)


def _group_sentences(sentences: list[tuple[str, int]]) -> list[list[tuple[str, int]]]:
    """Fill groups up to the token limit. Only a single longer sentence may exceed it."""
    groups = []
    current: list[tuple[str, int]] = []
    for sentence in sentences:
        if current and _count_tokens([*current, sentence]) > CHUNK_TOKEN_SIZE:
            groups.append(current)
            current = _overlap(current, sentence)
        current = [*current, sentence]
    if current:
        groups.append(current)
    return groups


def _overlap(
    previous: list[tuple[str, int]], next_sentence: tuple[str, int]
) -> list[tuple[str, int]]:
    """The last sentences of a group, as many as fit together with the next sentence."""
    first = max(len(previous) - CHUNK_OVERLAP_SENTENCES, 0)
    overlap = previous[first:]
    while overlap and _count_tokens([*overlap, next_sentence]) > CHUNK_TOKEN_SIZE:
        overlap = overlap[1:]
    return overlap


def _describe_chunk(
    sentences: list[tuple[str, int]], filename: str, index: int, total: int
) -> dict:
    doc_id = generate_doc_id(filename)
    text = " ".join(sentence for sentence, _ in sentences)
    page_numbers = [page for _, page in sentences]
    return {
        "chunk_id": f"{doc_id}_chunk_{index:04d}",
        "doc_id": doc_id,
        "filename": filename,
        "page_start": min(page_numbers),
        "page_end": max(page_numbers),
        "chunk_index": index,
        "total_chunks": total,
        "char_count": len(text),
        "original_text": text,
    }
