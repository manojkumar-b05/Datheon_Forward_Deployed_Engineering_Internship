"""Lazily-built application singletons (DB, Chroma, embedder, worker)."""
import threading
from concurrent.futures import ThreadPoolExecutor

from app.core.config import get_settings


class Container:
    def __init__(self):
        self._lock = threading.RLock()
        self._db = self._client = self._store = self._embedder = self._executor = None

    @property
    def db(self):
        with self._lock:
            if self._db is None:
                from app.db.sqlite import Database
                self._db = Database(get_settings().sqlite_path)
            return self._db

    @property
    def client(self):
        with self._lock:
            if self._client is None:
                from app.vectorstore.chroma_store import make_client
                s = get_settings()
                s.chroma_dir.mkdir(parents=True, exist_ok=True)
                self._client = make_client(s.chroma_dir)
            return self._client

    @property
    def store(self):
        with self._lock:
            if self._store is None:
                from app.vectorstore.chroma_store import ChromaStore
                s = get_settings()
                self._store = ChromaStore(self.client, s.collection_name, s.chroma_insert_batch)
            return self._store

    @property
    def embedder(self):
        with self._lock:
            if self._embedder is None:
                from app.embeddings.embedder import Embedder
                s = get_settings()
                self._embedder = Embedder(s.embedding_model, s.embedding_batch_size, self.db.cache,
                                          max_seq_length=s.embedding_max_seq_length)
            return self._embedder

    @embedder.setter
    def embedder(self, value):
        self._embedder = value

    @property
    def executor(self):
        with self._lock:
            if self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ingest")
            return self._executor

    def make_chunker(self, mode: str | None = None, size: int | None = None, overlap: int | None = None):
        from app.chunking.chunker import Chunker
        s = get_settings()
        return Chunker(size or s.chunk_size_tokens, s.chunk_overlap_tokens if overlap is None else overlap,
                       mode or s.chunking_mode, embed_fn=lambda texts: self.embedder.encode(texts),
                       threshold=s.semantic_threshold, min_tokens=s.semantic_min_tokens)

    def shutdown(self):
        if self._executor:
            self._executor.shutdown(wait=False, cancel_futures=True)


container = Container()
