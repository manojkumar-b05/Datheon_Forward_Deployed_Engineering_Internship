import numpy as np
import pytest

from app.container import container
from app.embeddings.embedder import Embedder
from app.vectorstore.chroma_store import ChromaStore
from app.vectorstore.filters import build_where
from tests.conftest import FakeModel


class CountingModel(FakeModel):
    def __init__(self):
        self.encoded = 0

    def encode(self, texts, **kw):
        self.encoded += len(texts)
        return super().encode(texts, **kw)


def test_embedder_dims_normalised_and_cache(client):
    m = CountingModel()
    e = Embedder("unit-model", 4, container.db.cache, model=m)
    v1 = e.encode(["alpha beta", "gamma delta", "alpha beta"])
    assert v1.shape == (3, 384) and np.allclose(np.linalg.norm(v1, axis=1), 1, atol=1e-5)
    assert m.encoded == 2  # duplicate text embedded once
    e.encode(["alpha beta", "gamma delta"])
    assert m.encoded == 2 and e.stats["cache_hits"] >= 2  # served from cache
    e.encode(["alpha beta"], use_cache=False)
    assert m.encoded == 3
    assert e.encode([]).shape == (0, 384)


def test_embedding_error_wrapped(client):
    class Boom:
        def encode(self, *a, **k):
            raise RuntimeError("boom")

    from app.core.exceptions import EmbeddingError
    with pytest.raises(EmbeddingError):
        Embedder("boom-model", 4, None, model=Boom()).encode(["x"])


def _store(name):
    return ChromaStore(container.client, name, insert_batch=2)


def _meta(doc, tier=1, dept="hr", date_int=20250101, idx=0):
    return {"document_id": doc, "access_tier": tier, "department": dept, "date_int": date_int,
            "file_type": "markdown", "chunk_index": idx}


def test_cosine_config_and_retrieval(client):
    st = _store("t_cosine")
    try:
        assert st.stats()["distance_metric"] == "cosine"
        e = Embedder("m", 4, None, model=FakeModel())
        texts = ["python programming language", "cooking pasta recipe", "python code tutorial"]
        st.upsert([f"c{i}" for i in range(3)], e.encode(texts), texts, [_meta("d", idx=i) for i in range(3)])
        hits = st.query(e.encode(["python programming"])[0], 3, build_where(4))
        assert hits[0]["text"] == "python programming language"
        assert hits[0]["similarity"] > hits[1]["similarity"] > hits[2]["similarity"] - 1e-9
        assert 0.99 >= hits[0]["similarity"] > 0.5
    finally:
        st.drop()


def test_upsert_idempotent_delete_update_filters(client):
    st = _store("t_ops")
    try:
        e = Embedder("m", 4, None, model=FakeModel())
        texts = ["alpha one", "alpha two", "beta three", "beta four", "gamma five"]
        ids = [f"x{i}" for i in range(5)]
        metas = [_meta("A", 1, "hr", 20240101, 0), _meta("A", 3, "hr", 20240601, 1), _meta("B", 2, "legal", 20250101, 0),
                 _meta("B", 4, "legal", 20250601, 1), _meta("C", 1, "sales", 20250901, 0)]
        vecs = e.encode(texts)
        st.upsert(ids, vecs, texts, metas)
        st.upsert(ids, vecs, texts, metas)  # duplicate IDs handled
        assert st.count() == 5
        q = e.encode(["alpha beta gamma"])[0]
        assert {h["chunk_id"] for h in st.query(q, 10, build_where(2))} == {"x0", "x2", "x4"}
        assert {h["chunk_id"] for h in st.query(q, 10, build_where(4, departments=["legal"]))} == {"x2", "x3"}
        from datetime import date
        got = st.query(q, 10, build_where(4, date_from=date(2024, 6, 1), date_to=date(2025, 1, 31)))
        assert {h["chunk_id"] for h in got} == {"x1", "x2"}
        assert st.update_document_metadata("B", {"department": "finance"}) == 2
        assert {h["chunk_id"] for h in st.query(q, 10, build_where(4, departments=["finance"]))} == {"x2", "x3"}
        assert st.delete_document("A") == 2 and st.count() == 3
        assert st.query(q, 0 + 1, build_where(4))  # top_k respected
    finally:
        st.drop()
