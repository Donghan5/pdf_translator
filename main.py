"""Easy PDF Translator: the command line program."""

import time
from pathlib import Path

import pdfplumber

from client import CppClient
from config import (
    CPP_SERVER_PORT,
    DEFAULT_SOURCE_LANG,
    DEFAULT_TARGET_LANG,
    GROQ_MODEL_TRANSLATE,
    INPUT_DIR,
    OUTPUT_DIR,
    SUPPORTED_LANGUAGES,
    ensure_directories,
    print_supported_languages,
    set_languages,
)
from parse import generate_doc_id
from process import process_pdf, process_txt
from rag import rag_loop
from translate import usage_tracker

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BOLD = "\033[1m"
RESET = "\033[0m"

BAR_WIDTH = 20


def ok(message: str) -> str:
    return f"{GREEN}✓ {message}{RESET}"


def err(message: str) -> str:
    return f"{RED}✗ {message}{RESET}"


def warn(message: str) -> str:
    return f"{YELLOW}! {message}{RESET}"


def format_time(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f}s"
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes}m {rest:02d}s"


def confirm(question: str) -> bool:
    """Everything except "n" and "no" means yes."""
    return input(f"\n   {question} [Y/n]: ").strip().lower() not in ("n", "no")


class ProgressBar:
    """Redraws one line after every chunk, with an estimate of the remaining time."""

    def __init__(self):
        self.start = time.time()

    def __call__(self, done: int, total: int, skipped: int):
        filled = BAR_WIDTH * done // total
        bar = "█" * filled + "░" * (BAR_WIDTH - filled)
        status = f"[SKIP: {skipped}] " if skipped else ""
        remaining = (time.time() - self.start) / done * (total - done)
        print(
            f"\r   Progress: {bar}  {done}/{total} chunks  {status}[ETA: {format_time(remaining)}]",
            end="\n" if done == total else "",
            flush=True,
        )


def main():
    print("=" * 60)
    print(f"   {BOLD}Easy PDF Translator v2.0{RESET}")
    print(f"   Model: Groq API ({GROQ_MODEL_TRANSLATE})")
    print("=" * 60)

    ensure_directories()
    client = connect_to_server()

    if not configure_languages():
        input("\nPress Enter to exit...")
        return

    files = discover_files()
    if not files:
        print(f"\n   No PDF or TXT files found in '{INPUT_DIR.name}/' folder.")
        print("   Please drop your files there and run again.")
        input("\nPress Enter to exit...")
        return

    if not confirm("▶ Start translation?"):
        print("   Cancelled.")
        return

    start = time.time()
    translated = translate_files(files, client)
    print_summary(len(translated), len(files) - len(translated), time.time() - start)

    if client and translated and confirm("Enter RAG QA mode?"):
        document = select_document(translated)
        rag_loop(generate_doc_id(document.name), document.name, client)

    print("\nDone.")


def connect_to_server() -> CppClient | None:
    """Return None if the VectorDB server does not run: translating works without it."""
    client = CppClient()
    if client.is_alive():
        print(ok(f"cpp_server connected (port: {CPP_SERVER_PORT})"))
        return client
    print(warn("cpp_server not reachable — VectorDB features disabled"))
    print("   Start it with: ./cpp_server/build/vectordb_server")
    return None


def configure_languages() -> bool:
    """Ask for both languages. Return False if they are the same."""
    print_supported_languages()
    print(f"\n   Source [{DEFAULT_SOURCE_LANG}] → Target [{DEFAULT_TARGET_LANG}]"
          f"  (Press Enter for defaults)")

    source = select_language(f"   Source [{DEFAULT_SOURCE_LANG}]: ", DEFAULT_SOURCE_LANG)
    target = select_language(f"   Target [{DEFAULT_TARGET_LANG}]: ", DEFAULT_TARGET_LANG)
    if source == target:
        print(f"   {warn('Source and target languages are the same!')}")
        return False

    set_languages(source, target)
    return True


def select_language(prompt: str, default: str) -> str:
    while True:
        code = input(prompt).strip().lower() or default
        if code in SUPPORTED_LANGUAGES:
            return code
        print(f"   {err('Invalid language code:')} '{code}'. Try again.")


def discover_files() -> list[Path]:
    """List the files in input/, PDFs first."""
    files = sorted(INPUT_DIR.glob("*.pdf")) + sorted(INPUT_DIR.glob("*.txt"))
    if files:
        print(f"\n{BOLD}Found {len(files)} file(s):{RESET}")
    for number, path in enumerate(files, 1):
        pages = get_pdf_page_count(path) if path.suffix == ".pdf" else None
        print(f"   [{number}] {path.name}" + (f"  ({pages} pages)" if pages else ""))
    return files


def get_pdf_page_count(path: Path) -> int | None:
    """Return None for a damaged file. The translation reports the error later."""
    try:
        with pdfplumber.open(path) as pdf:
            return len(pdf.pages)
    except Exception:
        return None


def translate_files(files: list[Path], client: CppClient | None) -> list[Path]:
    """Return the files that were translated."""
    translated = []
    for number, path in enumerate(files, 1):
        print("\n" + "-" * 60)
        print(f"{BOLD}[{number}/{len(files)}] {path.name}{RESET}")
        process = process_pdf if path.suffix == ".pdf" else process_txt
        if process(path, client=client, on_progress=ProgressBar()):
            translated.append(path)
    return translated


def print_summary(succeeded: int, failed: int, elapsed: float):
    usage = usage_tracker
    print("\n" + "=" * 60)
    print(f"   {BOLD}TRANSLATION COMPLETE{RESET}")
    print(f"   {ok(f'Successful: {succeeded}')}")
    if failed:
        print(f"   {err(f'Failed: {failed}')}")
    print(f"   Tokens: {usage.total_input_tokens:,} in + {usage.total_output_tokens:,} out"
          f" = {usage.total_tokens:,} total")
    if usage.skipped:
        print(f"   {YELLOW}Skipped chunks: {usage.skipped}{RESET}")
    print(f"   Elapsed: {format_time(elapsed)}")
    print(f"   Output folder: {OUTPUT_DIR}")
    print("=" * 60)


def select_document(documents: list[Path]) -> Path:
    if len(documents) == 1:
        return documents[0]

    print("\n   Select a document for QA:")
    for number, document in enumerate(documents, 1):
        print(f"   [{number}] {document.name}")
    while True:
        choice = input(f"   Document [1-{len(documents)}]: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(documents):
            return documents[int(choice) - 1]
        print(f"   {err('Invalid choice.')}")


if __name__ == "__main__":
    main()
