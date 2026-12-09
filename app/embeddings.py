from functools import lru_cache
import numpy as np


@lru_cache(maxsize=1)
def get_embedding_model(model_name: str):
    try:
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(model_name)
    except Exception as exc:
        raise RuntimeError("Embedding model could not be initialized.") from exc


def generate_embeddings(texts: list[str], model_name: str) -> np.ndarray:
    valid = [text.strip() for text in texts if text and text.strip()]
    if not valid:
        return np.empty((0, 384), dtype="float32")
    model = get_embedding_model(model_name)
    embeddings = model.encode(valid, normalize_embeddings=True, convert_to_numpy=True)
    return embeddings.astype("float32")
