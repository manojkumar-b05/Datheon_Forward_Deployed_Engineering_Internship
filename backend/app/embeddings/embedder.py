import hashlib
import logging
import threading
from time import perf_counter

import numpy as np

from app.core.exceptions import EmbeddingError

logger = logging.getLogger(__name__)


class Embedder:
    """Sentence-Transformers wrapper: lazy CPU load, batching, SQLite-backed cache, timing stats.

    `model` can be injected (used by tests); otherwise all-MiniLM-L6-v2 is loaded on first use.
    """

    def __init__(self, model_name: str, batch_size: int = 16, cache=None, model=None, max_seq_length: int = 256):
        self.model_name, self.batch_size, self.cache = model_name, batch_size, cache
        self.max_seq_length = max_seq_length
        self._model = model
        self.dim = 384
        self.load_seconds = 0.0
        self._lock = threading.Lock()
        self.stats = {"calls": 0, "texts": 0, "computed": 0, "cache_hits": 0, "seconds": 0.0}

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self):
        if self._model is None:
            t0 = perf_counter()
            try:
                from sentence_transformers import SentenceTransformer

                model = SentenceTransformer(self.model_name, device="cpu")
                model.max_seq_length = self.max_seq_length
                self.dim = int(model.get_sentence_embedding_dimension())
            except Exception as exc:
                raise EmbeddingError(f"Could not load embedding model '{self.model_name}': {exc}") from exc
            self._model = model
            self.load_seconds = perf_counter() - t0
            logger.info("Loaded %s (dim=%d) in %.1fs", self.model_name, self.dim, self.load_seconds)
        return self._model

    def _key(self, text: str) -> str:
        return hashlib.sha256(f"{self.model_name}\x00{text}".encode("utf-8")).hexdigest()

    def encode(self, texts: list[str], use_cache: bool = True, batch_size: int | None = None) -> np.ndarray:
        """Returns L2-normalised float32 vectors, shape (len(texts), dim)."""
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        t0 = perf_counter()
        keys = [self._key(t) for t in texts]
        found = self.cache.get_many(list(set(keys))) if (use_cache and self.cache) else {}
        todo: dict[str, str] = {}
        for k, t in zip(keys, texts):
            if k not in found and k not in todo:
                todo[k] = t  # identical texts are embedded once per call
        if todo:
            model = self.load()
            try:
                with self._lock:
                    vecs = model.encode(list(todo.values()), batch_size=batch_size or self.batch_size,
                                        normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
            except Exception as exc:
                raise EmbeddingError(f"Embedding generation failed: {exc}") from exc
            vecs = np.asarray(vecs, dtype=np.float32)
            self.dim = int(vecs.shape[1])
            new = dict(zip(todo.keys(), vecs))
            if use_cache and self.cache:
                self.cache.put_many(new, self.model_name)
            found.update(new)
        out = np.stack([found[k] for k in keys])
        self.stats["calls"] += 1
        self.stats["texts"] += len(texts)
        self.stats["computed"] += len(todo)
        self.stats["cache_hits"] += sum(1 for k in keys if k not in todo)
        self.stats["seconds"] += perf_counter() - t0
        return out
