import uuid
from pathlib import Path
from qdrant_client import QdrantClient, models
from app.config import get_settings
from app import embeddings
from typing import Optional, cast
_client: Optional[QdrantClient] = None


def embedding_dimension() -> int:
    dimension = getattr(embeddings, "EMBEDDING_DIMENSION", None)
    if dimension is not None:
        return int(dimension)

    for name in ("get_embedding_model", "get_model"):
        get_model = getattr(embeddings, name, None)
        if callable(get_model):
            model = get_model()
            get_dimension = getattr(model, "get_sentence_embedding_dimension", None)
            if callable(get_dimension):
                return int(cast(int, get_dimension()))

    raise RuntimeError("Unable to determine embedding dimension from app.embeddings")

def get_client() -> QdrantClient:
    global _client
    if _client is None:
        s = get_settings()
        if s.qdrant_url:
            _client = QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key or None)
        else:
            path = Path(s.qdrant_path)
            path.mkdir(parents=True, exist_ok=True)
            #_client = QdrantClient(path=str(path))
            _client = QdrantClient(path=str(path), api_key=s.qdrant_api_key or None)
        ensure_collection()
    return _client

def ensure_collection() -> None:
    s = get_settings()
    client = _client
    if client is None:
        return
    names = {c.name for c in client.get_collections().collections}
    if s.collection_name not in names:
        client.create_collection(
            collection_name=s.collection_name,
            vectors_config=models.VectorParams(size=embedding_dimension(), distance=models.Distance.COSINE),
        )

def upsert_chunks(document_id: str, filename: str, chunks, vectors) -> None:
    s = get_settings()
    client = get_client()
    points = []
    for chunk, vector in zip(chunks, vectors):
        point_id = str(
    uuid.uuid5(
        uuid.NAMESPACE_URL,
        "policymind:{}:{}".format(document_id, chunk.chunk_index),
    )
)
        points.append(models.PointStruct(
            id=point_id,
            vector=vector,
            payload={
                "document_id": document_id,
                "filename": filename,
                "chunk_id": str(chunk.chunk_index),
                "page": chunk.page,
                "section": chunk.section,
                "text": chunk.text,
            },
        ))
    if points:
        client.upsert(collection_name=s.collection_name, points=points, wait=True)

def search_vectors(vector: list[float], limit: int):
    s = get_settings()
    return get_client().query_points(
        collection_name=s.collection_name,
        query=vector,
        limit=limit,
        with_payload=True,
    ).points

def delete_document(document_id: str) -> None:
    s = get_settings()
    get_client().delete(
        collection_name=s.collection_name,
        points_selector=models.FilterSelector(
            filter=models.Filter(must=[
                models.FieldCondition(key="document_id", match=models.MatchValue(value=document_id))
            ])
        ),
        wait=True,
    )

def collection_count() -> int:
    s = get_settings()
    result = get_client().count(collection_name=s.collection_name, exact=True)
    return result.count
