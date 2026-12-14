import hashlib
import os
import re
import tempfile

os.environ["VEXORA_DATA_DIR"] = tempfile.mkdtemp(prefix="vexora_test_")
os.environ["VEXORA_INGEST_INLINE"] = "true"
os.environ["VEXORA_ADMIN_EMAIL"] = "admin@test.dev"
os.environ["VEXORA_ADMIN_PASSWORD"] = "TestAdmin12345"
os.environ["VEXORA_SIGNUP_RATE_LIMIT"] = "200"

from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

SAMPLES = Path(__file__).resolve().parents[1] / "sample_data"


class FakeModel:
    """TEST-ONLY deterministic stand-in for SentenceTransformer (hashed bag-of-words, 384-d).
    Never used for benchmarks or the running app."""

    def encode(self, texts, batch_size=32, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False):
        out = np.zeros((len(texts), 384), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 384] += 1.0
        n = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.where(n == 0, 1, n)


HEAD = {"viewer": {"X-API-Key": "viewer-key"}, "analyst": {"X-API-Key": "analyst-key"},
        "manager": {"X-API-Key": "manager-key"}, "admin": {"X-API-Key": "admin-key"}}


@pytest.fixture(scope="session")
def client():
    from app.container import container
    from app.embeddings.embedder import Embedder
    from app.main import app

    with TestClient(app) as c:
        container.embedder = Embedder("test-fake-model", 16, container.db.cache, model=FakeModel())
        yield c


@pytest.fixture(scope="session")
def samples():
    return SAMPLES


@pytest.fixture()
def headers():
    return HEAD
