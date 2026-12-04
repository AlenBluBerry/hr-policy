import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from app.chunking import chunk_pages
from app.config import get_settings
from app.embeddings import embed_texts
from app.extraction import extract_document
from app.vector_store import delete_document, search_vectors, upsert_chunks


def _manifest_path() -> Path:
    settings = get_settings()
    directory = Path(settings.documents_dir)
    directory.mkdir(parents=True, exist_ok=True)
    return directory / "manifest.json"


def _load_manifest() -> Dict:
    path = _manifest_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _save_manifest(data: Dict) -> None:
    path = _manifest_path()
    temporary_path = path.with_suffix(".json.tmp")
    temporary_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _document_id(path: Path, original_filename: str) -> str:
    """Hash the complete file contents and name; avoid partial-content collisions."""
    digest = hashlib.sha256()
    digest.update(original_filename.encode("utf-8", errors="replace"))
    digest.update(b"\0")
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()[:24]


def ingest_file(path: Path, original_filename: str) -> Dict:
    settings = get_settings()
    pages = extract_document(path)
    chunks = chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise ValueError("Document produced no usable text chunks.")

    document_id = _document_id(path, original_filename)
    vectors = embed_texts([chunk.text for chunk in chunks])

    # Deterministic point IDs make re-indexing the same document idempotent.
    delete_document(document_id)
    upsert_chunks(document_id, original_filename, chunks, vectors)

    manifest = _load_manifest()
    record = {
        "document_id": document_id,
        "filename": original_filename,
        "pages": len(pages),
        "chunks": len(chunks),
        "indexed_at": datetime.now(timezone.utc).isoformat(),
    }
    manifest[document_id] = record
    _save_manifest(manifest)
    return record


def list_documents() -> List[Dict]:
    return list(_load_manifest().values())


def remove_document(document_id: str) -> bool:
    manifest = _load_manifest()
    if document_id not in manifest:
        return False
    delete_document(document_id)
    del manifest[document_id]
    _save_manifest(manifest)
    return True


def retrieve(question: str, top_k: int, threshold: float) -> List[Dict]:
    query_vectors = embed_texts([question])
    if not query_vectors:
        return []

    points = search_vectors(query_vectors[0], top_k)
    results = []
    for point in points:
        payload = point.payload or {}
        score = float(point.score if point.score is not None else 0.0)
        if score < threshold:
            continue
        results.append(
            {
                "document_id": payload.get("document_id", ""),
                "filename": payload.get("filename", "unknown"),
                "page": payload.get("page"),
                "chunk_id": payload.get("chunk_id", ""),
                "score": round(score, 4),
                "text": payload.get("text", ""),
            }
        )
    return results


def extractive_answer(question: str, sources: List[Dict]) -> str:
    """Return retrieved evidence verbatim; this function intentionally uses no LLM."""
    if not sources:
        return "I couldn't find sufficiently relevant evidence in the indexed HR documents."

    passages = []
    for index, source in enumerate(sources, start=1):
        citation = "[{}. {}".format(index, source["filename"])
        if source.get("page") is not None:
            citation += ", page {}".format(source["page"])
        citation += "]"
        passages.append("{}\n{}".format(citation, source["text"]))
    return "\n\n".join(passages)


def ensure_document_indexed(path: Path) -> Dict:
    filename = path.name
    document_id = _document_id(path, filename)

    manifest = _load_manifest()

    # Avoid indexing the same PDF again on every restart.
    if document_id in manifest:
        return manifest[document_id]

    return ingest_file(path, filename)