# Implementation stack

Python 3.11 runs the local FastAPI desk with Jinja2, vendored HTMX and SQLite WAL. The SQL effective window is inclusive at its start and exclusive at its end. Superseded versions remain eligible within their historical window.

Lexical search uses an FTS5 table containing eligible passages, with a BM25Okapi fallback. BGE-small creates normalized vectors. An exact FAISS ID-mapped index contains only the authorized subset for the date. Reciprocal rank fusion uses a constant of 60. BGE reranks at most 20 pairs. Five passages form the generation context.

llama.cpp serves the pinned Qwen3-4B-Instruct-2507 Q4_K_M model on CPU. The app starts its own local server with a per-process API key. Pydantic schemas constrain structured outputs. Model directories and their SHA-256 manifests are in the registry. The dependency lock covers transitive Python dependencies for the supported interpreter.
