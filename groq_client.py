"""The one Groq client that translation and question answering share."""

from functools import cache

from groq import Groq

import config


@cache
def get_client() -> Groq:
    """Create the client on first use, so the program starts without a key."""
    if not config.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not set. Add it to your .env file or environment.")
    return Groq(api_key=config.GROQ_API_KEY)


def ask(model: str, prompt: str, max_tokens: int):
    """Send one prompt and return the whole response (text and token usage)."""
    return get_client().chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=max_tokens,
    )
