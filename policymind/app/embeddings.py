from functools import lru_cache
from typing import List

from sentence_transformers import SentenceTransformer

from app.config import get_settings


@lru_cache(maxsize=1)
def get_embedding_model():
    settings = get_settings()
    return SentenceTransformer(settings.embedding_model, device="cpu")


def embed_texts(texts: List[str]) -> List[List[float]]:
    if not texts:
        return []

    vectors = get_embedding_model().encode(
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
        batch_size=32,
    )
    return vectors.tolist()


def embedding_dimension() -> int:
    dimension = get_embedding_model().get_sentence_embedding_dimension()
    if dimension is None:
        raise RuntimeError("The embedding model did not report its vector dimension.")
    return int(dimension)
