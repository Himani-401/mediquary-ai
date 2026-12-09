import numpy as np
from app import vector_store


class FakeStore(vector_store.SessionStore):
    pass


def test_session_isolation(monkeypatch):
    monkeypatch.setattr(
        "app.vector_store.generate_embeddings",
        lambda texts, model: np.ones((len(texts), 384), dtype="float32"),
    )
    store = vector_store.SessionStore()
    chunks = [{"text": "private report", "page_number": 1}]
    doc_a = store.add_document("a", "a.pdf", [{"page_number": 1}], chunks, "model")
    doc_b = store.add_document("b", "b.pdf", [{"page_number": 1}], chunks, "model")
    assert store.get_document("a", doc_a)
    assert not store.get_document("a", doc_b)
