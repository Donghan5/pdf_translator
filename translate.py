"""Translate chunks with the Groq API, with pauses and retries for its rate limit."""

import time

from groq import APIError, RateLimitError

import config
import groq_client
from parse import estimate_tokens

REQUEST_DELAY = 0.5  # seconds between two chunks
MAX_RETRIES = 3
BACKOFF_BASE = 1     # seconds, doubled after every failed attempt
MIN_OUTPUT_TOKENS = 256


class UsageTracker:
    """Adds up tokens and chunks over all files of a run."""

    def __init__(self):
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.translations = 0
        self.skipped = 0

    @property
    def total_tokens(self) -> int:
        return self.total_input_tokens + self.total_output_tokens

    def add(self, input_tokens: int, output_tokens: int):
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.translations += 1

    def add_skip(self):
        self.skipped += 1


usage_tracker = UsageTracker()


def translate_chunk(
    chunk_text: str,
    chunk_num: int,
    total_chunks: int,
    source_lang: str | None = None,
    target_lang: str | None = None,
) -> tuple[str | None, int, int]:
    """Return (translation, input tokens, output tokens), or (None, 0, 0) if all attempts fail."""
    label = f"Chunk {chunk_num}/{total_chunks}"
    prompt = _build_prompt(
        chunk_text, source_lang or config.SOURCE_LANG, target_lang or config.TARGET_LANG
    )
    max_tokens = max(int(estimate_tokens(chunk_text) * 1.5), MIN_OUTPUT_TOKENS)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = groq_client.ask(config.GROQ_MODEL_TRANSLATE, prompt, max_tokens)
        except APIError as error:
            reason = "rate-limited" if isinstance(error, RateLimitError) else f"API error: {error}"
            print(f"   {label} {reason} (attempt {attempt}/{MAX_RETRIES})")
            if attempt < MAX_RETRIES:
                time.sleep(BACKOFF_BASE * 2 ** (attempt - 1))
            continue

        usage = response.usage
        print(f"   {label} translated ({usage.prompt_tokens}+{usage.completion_tokens} tokens)")
        translation = response.choices[0].message.content.strip()
        return translation, usage.prompt_tokens, usage.completion_tokens

    print(f"   [SKIP] {label} failed after {MAX_RETRIES} attempts")
    return None, 0, 0


def translate_text(
    chunks: list[dict],
    source_lang: str | None = None,
    target_lang: str | None = None,
    on_progress=None,
) -> list[tuple[dict, str]]:
    """
    Return (chunk, translation) pairs. Chunks that cannot be translated are left out.

    The translation is also saved in chunk["translated_text"].
    on_progress(done, total, skipped) is called after every chunk.
    """
    results = []
    for number, chunk in enumerate(chunks, 1):
        if number > 1:
            time.sleep(REQUEST_DELAY)

        translation, input_tokens, output_tokens = translate_chunk(
            chunk["original_text"], number, len(chunks), source_lang, target_lang
        )
        if translation is None:
            usage_tracker.add_skip()
        else:
            usage_tracker.add(input_tokens, output_tokens)
            chunk["translated_text"] = translation
            results.append((chunk, translation))

        if on_progress:
            on_progress(number, len(chunks), number - len(results))
    return results


def _build_prompt(text: str, source_lang: str, target_lang: str) -> str:
    source = config.get_language_name(source_lang)
    target = config.get_language_name(target_lang)
    return (
        f"Translate the following text from {source} to {target}.\n"
        f"Output only the translated text, no explanations.\n\n"
        f"Text:\n{text}"
    )
