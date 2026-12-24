"""Translate one file: read, split, store, translate, store again, save."""

import shutil
import time
from pathlib import Path

from client import CppClient
from config import OUTPUT_DIR, PROCESSED_DIR
from parse import extract_text_from_pdf, extract_text_from_txt, split_into_chunks
from translate import translate_text

# What the VectorDB returns together with a chunk (claude.md, section 4).
METADATA_KEYS = (
    "filename", "page_start", "page_end", "chunk_index", "total_chunks", "char_count",
    "translated_text",
)


class FileStats:
    """What happened to the chunks of one file."""

    def __init__(self, filename: str):
        self.filename = filename
        self.chunks_total = 0
        self.chunks_translated = 0
        self.chunks_stored = 0
        self.chunks_store_failed = 0
        self.start_time = time.time()

    @property
    def chunks_skipped(self) -> int:
        return self.chunks_total - self.chunks_translated

    @property
    def elapsed(self) -> float:
        return time.time() - self.start_time

    def print_summary(self):
        print(f"\n   --- {self.filename} Stats ---")
        print(f"      Chunks total:        {self.chunks_total}")
        print(f"      Stored in VectorDB:  {self.chunks_stored}")
        if self.chunks_store_failed:
            print(f"      Store failures:      {self.chunks_store_failed}")
        print(f"      Translated:          {self.chunks_translated}")
        if self.chunks_skipped:
            print(f"      Skipped:             {self.chunks_skipped}")
        print(f"      Elapsed:             {self.elapsed:.1f}s")


def process_pdf(pdf_path: Path, client: CppClient | None = None, on_progress=None) -> bool:
    """Return whether a translation was saved. Errors are printed, not raised."""
    try:
        pages = extract_text_from_pdf(pdf_path)
        return _run_pipeline(pages, pdf_path, client, on_progress)
    except Exception as error:
        print(f"\n   Failed to process {pdf_path.name}: {error}")
        return False


def process_txt(txt_path: Path, client: CppClient | None = None, on_progress=None) -> bool:
    """Like process_pdf. The whole text counts as page 1."""
    try:
        pages = [{"page": 1, "text": extract_text_from_txt(txt_path)}]
        return _run_pipeline(pages, txt_path, client, on_progress)
    except Exception as error:
        print(f"\n   Failed to process {txt_path.name}: {error}")
        return False


def _run_pipeline(
    pages: list[dict], file_path: Path, client: CppClient | None, on_progress=None
) -> bool:
    stats = FileStats(file_path.name)

    chunks = split_into_chunks(pages, filename=file_path.name)
    if not chunks:
        print(f"   No text found in {file_path.name}. Skipping.")
        return False
    stats.chunks_total = len(chunks)

    # Stored before the translation, so that the text is searchable even if that fails.
    _store_originals(client, chunks, stats)
    results = translate_text(chunks, on_progress=on_progress)
    stats.chunks_translated = len(results)

    if results:
        _add_translations(client, [chunk for chunk, _ in results])
        _save_translation(file_path, [translation for _, translation in results])
        shutil.move(file_path, PROCESSED_DIR / file_path.name)
        print(f"   Moved original to: processed/{file_path.name}")
    else:
        print(f"   No chunks translated for {file_path.name}. Skipping save.")

    stats.print_summary()
    return bool(results)


def _store_originals(client: CppClient | None, chunks: list[dict], stats: FileStats):
    if client is None:
        return
    for chunk in chunks:
        if _store_chunk(client, chunk):
            stats.chunks_stored += 1
        else:
            stats.chunks_store_failed += 1


def _add_translations(client: CppClient | None, chunks: list[dict]):
    """Store the chunks again. The same ID replaces the entry without a translation."""
    if client is None:
        return
    for chunk in chunks:
        _store_chunk(client, chunk)


def _store_chunk(client: CppClient, chunk: dict) -> bool:
    """A failure is only reported: the translation is worth having without the VectorDB."""
    try:
        client.store_chunk(
            chunk_id=chunk["chunk_id"],
            doc_id=chunk["doc_id"],
            text=chunk["original_text"],
            metadata={key: chunk[key] for key in METADATA_KEYS if key in chunk},
        )
        return True
    except Exception as error:
        print(f"   [WARN] Failed to store chunk {chunk['chunk_id']}: {error}")
        return False


def _save_translation(file_path: Path, translations: list[str]):
    output_path = OUTPUT_DIR / f"{file_path.stem}_translated.txt"
    text = "\n\n".join(translations)
    output_path.write_text(f"# {file_path.stem} - Translated\n\n{text}", encoding="utf-8")
    print(f"\n   Saved: {output_path.name}")
