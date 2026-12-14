import logging

import chromadb
import numpy as np
from chromadb.config import Settings as ChromaSettings

logger = logging.getLogger(__name__)


def make_client(path) -> "chromadb.ClientAPI":
    return chromadb.PersistentClient(path=str(path), settings=ChromaSettings(anonymized_telemetry=False))


class ChromaStore:
    """One ChromaDB collection configured for cosine distance (HNSW)."""

    def __init__(self, client, name: str, insert_batch: int = 256):
        self.client, self.name, self.insert_batch = client, name, insert_batch
        self.collection = client.get_or_create_collection(
            name=name, metadata={"hnsw:space": "cosine"}, embedding_function=None
        )

    def upsert(self, ids: list[str], embeddings: np.ndarray, documents: list[str], metadatas: list[dict]) -> None:
        """Batch insert. Upsert makes re-ingestion idempotent (duplicate IDs are overwritten)."""
        n = len(ids)
        if not (n == len(embeddings) == len(documents) == len(metadatas)):
            raise ValueError("ids, embeddings, documents and metadatas must have equal length")
        b = self.insert_batch
        for i in range(0, n, b):
            self.collection.upsert(ids=ids[i:i + b], embeddings=embeddings[i:i + b].tolist(),
                                   documents=documents[i:i + b], metadatas=metadatas[i:i + b])

    def query(self, embedding: np.ndarray, top_k: int, where: dict) -> list[dict]:
        total = self.collection.count()
        if total == 0:
            return []
        res = self.collection.query(query_embeddings=[embedding.tolist()], n_results=min(top_k, total),
                                    where=where, include=["documents", "metadatas", "distances"])
        hits = []
        for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]):
            hits.append({"chunk_id": cid, "text": doc, "metadata": meta, "distance": float(dist),
                         "similarity": max(-1.0, min(1.0, 1.0 - float(dist)))})  # cosine distance -> similarity
        return hits

    def get_document_chunks(self, document_id: str, limit: int = 50, offset: int = 0) -> list[dict]:
        res = self.collection.get(where={"document_id": document_id}, include=["documents", "metadatas"],
                                  limit=limit, offset=offset)
        rows = [{"chunk_id": i, "text": d, "metadata": m} for i, d, m in zip(res["ids"], res["documents"], res["metadatas"])]
        return sorted(rows, key=lambda r: r["metadata"].get("chunk_index", 0))

    def _ids(self, document_id: str) -> list[str]:
        return self.collection.get(where={"document_id": document_id}, include=[])["ids"]

    def delete_document(self, document_id: str) -> int:
        ids = self._ids(document_id)
        for i in range(0, len(ids), 500):
            self.collection.delete(ids=ids[i:i + 500])
        return len(ids)

    def update_document_metadata(self, document_id: str, fields: dict) -> int:
        res = self.collection.get(where={"document_id": document_id}, include=["metadatas"])
        ids, metas = res["ids"], [{**m, **fields} for m in res["metadatas"]]
        for i in range(0, len(ids), 500):
            self.collection.update(ids=ids[i:i + 500], metadatas=metas[i:i + 500])
        return len(ids)

    def count(self) -> int:
        return self.collection.count()

    def stats(self) -> dict:
        md = self.collection.metadata or {}
        return {"collection": self.name, "vectors": self.count(), "distance_metric": md.get("hnsw:space", "unknown")}

    def drop(self) -> None:
        self.client.delete_collection(self.name)
