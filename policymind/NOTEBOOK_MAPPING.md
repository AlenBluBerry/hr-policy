# Mapping from your Colab notebook

This project preserves the original notebook's core retrieval choices while removing generative components.

| Original notebook | New implementation |
|---|---|
| Cell 5: PyMuPDF PDF extraction | `app/extraction.py` (now extracts every page and supports PDF/TXT/MD) |
| Cell 6: 1,800 chars / 250 overlap section-aware chunking | `app/chunking.py` |
| Cell 7: `BAAI/bge-small-en-v1.5` | `app/embeddings.py` |
| Cells 9–10: Qdrant cosine collection and upsert | `app/vector_store.py` |
| Cell 11: vector retrieval | `app/services.py` and `/api/v1/search` |
| Cells 12–21: Laya + Qwen reasoning / generation | Removed |
| Cell 22: context builder | Structured `sources` returned by API |
| Cells 23–27: LLM-based MVP and interactive console | `/api/v1/chat` REST endpoint |

Improvements: all documents are ingested, page numbers are retained, indexing is not destructive on startup, source metadata is returned to the frontend, and an optional API key protects mutation and retrieval endpoints.

Important: this is retrieval-only/extractive. It does not implement generative answer synthesis, policy interpretation, or OCR for scanned PDFs.
