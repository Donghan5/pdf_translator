# PDF Translator

A command line program that translates PDF and text files with the Groq API and then answers questions about them.

## How it works

```
input/file.pdf ──> split into chunks ──> translate (Groq) ──> output/file_translated.txt
                          │                     │
                          └──> VectorDB (C++) <─┘
                                     │
question ──> find similar chunks ────┴──> answer from these chunks (Groq)
```

1. The text is split into chunks of about 1500 tokens. Sentences are never cut, and every chunk repeats the last two sentences of the previous one, so that the context is not lost.
2. The chunks are stored in a small vector database, written in C++, and translated one after the other. If the API refuses a chunk three times, it is skipped and the rest continues.
3. The translation is saved in `output/`, and the original moves to `processed/`.
4. You can then ask questions. The program finds the five most similar chunks, sends them to the model with your question, and names the source pages.

## Run

Requires Python 3.11 or newer, CMake, a C++17 compiler and a [Groq API key](https://console.groq.com/keys).

```bash
./launch.sh
```

The first run creates `.env` and stops. Enter your `GROQ_API_KEY` there and put your files into `input/`. From then on, the script installs the packages, builds and starts the C++ server, and starts the program.

Without the C++ server, translating still works, but questions are not available:

```bash
pip install -r requirements.txt
python main.py
```

The other settings (models, languages, chunk size, server address) are listed in `.env.example`.

## Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest
```

The tests need neither a key nor the C++ server.

## Limitations

- Only text is read. Scanned pages and images are skipped, and the layout is not kept.
- The search compares words, not meaning, and it searches the original text. Ask with words from the original document.
- The database lives in memory and is empty after a restart of the server.
- The original text is sent to the Groq API.

## Structure

| Path | Content |
|---|---|
| `main.py` | Program flow, questions to the user, progress bar |
| `process.py` | Steps for one file |
| `parse.py` | Reading files, splitting into chunks |
| `translate.py`, `rag.py`, `groq_client.py` | Translation, answers, and the shared API client |
| `client.py` | Connection to the C++ server |
| `cpp_server/` | `server` accepts connections, `connection` reads and writes messages, `request_handler` answers them with `vector_db` and `embedder` |

![Planned architecture](pdf_translator_arch.png)

The picture shows a planned architecture, not the current code.
