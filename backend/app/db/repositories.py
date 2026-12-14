import json

import numpy as np

DOC_COLUMNS = {
    "document_id", "sha256", "filename", "file_type", "department", "access_tier",
    "document_date", "ingestion_timestamp", "status", "error", "size_bytes", "page_count",
    "chunk_count", "source_path", "timings_json", "embedding_model", "embedding_dim",
    "total_seconds", "metadata_source",
}


def _decode_doc(row: dict) -> dict:
    row = dict(row)
    raw = row.pop("timings_json", None)
    row["timings"] = json.loads(raw) if raw else None
    return row


class DocumentRepo:
    def __init__(self, db):
        self.db = db

    def get(self, document_id: str) -> dict | None:
        rows = self.db.query("SELECT * FROM documents WHERE document_id=?", (document_id,))
        return _decode_doc(rows[0]) if rows else None

    def create(self, row: dict) -> None:
        cols = [c for c in row if c in DOC_COLUMNS]
        sql = f"INSERT OR REPLACE INTO documents ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
        self.db.execute(sql, tuple(row[c] for c in cols))

    def update(self, document_id: str, **fields) -> None:
        bad = set(fields) - DOC_COLUMNS
        if bad:
            raise ValueError(f"Unknown document columns: {bad}")
        if not fields:
            return
        sets = ", ".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE documents SET {sets} WHERE document_id=?", (*fields.values(), document_id))

    def delete(self, document_id: str) -> None:
        self.db.execute("DELETE FROM documents WHERE document_id=?", (document_id,))

    def list_docs(self, max_tier: int, status=None, department=None, file_type=None, q=None,
             limit: int = 50, offset: int = 0) -> tuple[list[dict], int]:
        where, params = ["access_tier<=?"], [max_tier]
        for col, val in (("status", status), ("department", department), ("file_type", file_type)):
            if val:
                where.append(f"{col}=?")
                params.append(val)
        if q:
            where.append("filename LIKE ?")
            params.append(f"%{q}%")
        clause = " AND ".join(where)
        total = self.db.query(f"SELECT COUNT(*) n FROM documents WHERE {clause}", tuple(params))[0]["n"]
        rows = self.db.query(
            f"SELECT * FROM documents WHERE {clause} ORDER BY ingestion_timestamp DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        )
        return [_decode_doc(r) for r in rows], total

    def summary(self, max_tier: int) -> dict:
        r = self.db.query(
            """SELECT COUNT(*) total,
                      COALESCE(SUM(status='completed'),0) completed,
                      COALESCE(SUM(status='failed'),0) failed,
                      COALESCE(SUM(status IN ('queued','processing')),0) active,
                      COALESCE(SUM(CASE WHEN status='completed' THEN chunk_count END),0) chunks,
                      COALESCE(SUM(CASE WHEN status='completed' THEN total_seconds END),0) seconds
               FROM documents WHERE access_tier<=?""",
            (max_tier,),
        )[0]
        return r

    def group_count(self, column: str, max_tier: int) -> list[dict]:
        if column not in {"department", "file_type", "access_tier", "status"}:
            raise ValueError(column)
        return self.db.query(
            f"SELECT {column} AS key, COUNT(*) AS count FROM documents WHERE access_tier<=? GROUP BY {column} ORDER BY count DESC",
            (max_tier,),
        )

    def per_day(self, max_tier: int, days: int = 14) -> list[dict]:
        return self.db.query(
            """SELECT substr(ingestion_timestamp,1,10) AS day, COUNT(*) AS documents,
                      COALESCE(SUM(chunk_count),0) AS chunks
               FROM documents WHERE access_tier<=? AND status='completed'
               GROUP BY day ORDER BY day DESC LIMIT ?""",
            (max_tier, days),
        )[::-1]

    def date_range(self, max_tier: int) -> dict:
        return self.db.query(
            "SELECT MIN(document_date) min_date, MAX(document_date) max_date FROM documents WHERE access_tier<=? AND status='completed'",
            (max_tier,),
        )[0]


class CacheRepo:
    """Embedding cache keyed by sha256(model + text)."""

    def __init__(self, db):
        self.db = db

    def get_many(self, keys: list[str]) -> dict[str, np.ndarray]:
        out: dict[str, np.ndarray] = {}
        for i in range(0, len(keys), 500):
            part = keys[i:i + 500]
            rows = self.db.query(
                f"SELECT cache_key, vector FROM embedding_cache WHERE cache_key IN ({','.join('?' * len(part))})",
                tuple(part),
            )
            for r in rows:
                out[r["cache_key"]] = np.frombuffer(r["vector"], dtype=np.float32).copy()
        return out

    def put_many(self, items: dict[str, np.ndarray], model: str) -> None:
        rows = [(k, model, int(v.shape[0]), v.astype(np.float32).tobytes()) for k, v in items.items()]
        self.db.executemany(
            "INSERT OR REPLACE INTO embedding_cache (cache_key, model, dim, vector) VALUES (?,?,?,?)", rows
        )

    def count(self) -> int:
        return self.db.query("SELECT COUNT(*) n FROM embedding_cache")[0]["n"]


class BenchmarkRepo:
    def __init__(self, db):
        self.db = db

    def create_run(self, run_id: str, created_at: str, config: dict) -> None:
        self.db.execute(
            "INSERT INTO benchmark_runs (run_id, created_at, status, config_json) VALUES (?,?,?,?)",
            (run_id, created_at, "running", json.dumps(config)),
        )

    def finish_run(self, run_id: str, status: str, error: str | None = None) -> None:
        self.db.execute("UPDATE benchmark_runs SET status=?, error=? WHERE run_id=?", (status, error, run_id))

    def add_result(self, run_id: str, batch_size: int, repeat_idx: int, metrics: dict) -> None:
        self.db.execute(
            "INSERT INTO benchmark_results (run_id, batch_size, repeat_idx, metrics_json) VALUES (?,?,?,?)",
            (run_id, batch_size, repeat_idx, json.dumps(metrics)),
        )

    def list_runs(self) -> list[dict]:
        runs = self.db.query("SELECT * FROM benchmark_runs ORDER BY created_at DESC")
        for r in runs:
            r["config"] = json.loads(r.pop("config_json"))
        return runs

    def get_run(self, run_id: str) -> dict | None:
        rows = self.db.query("SELECT * FROM benchmark_runs WHERE run_id=?", (run_id,))
        if not rows:
            return None
        run = rows[0]
        run["config"] = json.loads(run.pop("config_json"))
        res = self.db.query(
            "SELECT batch_size, repeat_idx, metrics_json FROM benchmark_results WHERE run_id=? ORDER BY batch_size, repeat_idx",
            (run_id,),
        )
        run["results"] = [
            {"batch_size": r["batch_size"], "repeat": r["repeat_idx"], **json.loads(r["metrics_json"])} for r in res
        ]
        return run


USER_COLUMNS = {"email", "full_name", "password_hash", "tier", "is_active", "last_login",
                "failed_attempts", "locked_until"}


class UserRepo:
    def __init__(self, db):
        self.db = db

    def create(self, row: dict) -> None:
        cols = list(row)
        self.db.execute(f"INSERT INTO users ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                        tuple(row[c] for c in cols))

    def get(self, user_id: str) -> dict | None:
        r = self.db.query("SELECT * FROM users WHERE id=?", (user_id,))
        return r[0] if r else None

    def get_by_email(self, email: str) -> dict | None:
        r = self.db.query("SELECT * FROM users WHERE email=?", (email.lower(),))
        return r[0] if r else None

    def update(self, user_id: str, **fields) -> None:
        bad = set(fields) - USER_COLUMNS
        if bad:
            raise ValueError(f"Unknown user columns: {bad}")
        if fields:
            sets = ", ".join(f"{k}=?" for k in fields)
            self.db.execute(f"UPDATE users SET {sets} WHERE id=?", (*fields.values(), user_id))

    def list_all(self) -> list[dict]:
        return self.db.query("SELECT * FROM users ORDER BY created_at DESC")

    def revoke(self, jti: str, expires_at: int) -> None:
        self.db.execute("INSERT OR IGNORE INTO revoked_tokens (jti, expires_at) VALUES (?,?)", (jti, expires_at))

    def is_revoked(self, jti: str) -> bool:
        return bool(self.db.query("SELECT 1 FROM revoked_tokens WHERE jti=?", (jti,)))

    def purge_expired_revocations(self, now: int) -> None:
        self.db.execute("DELETE FROM revoked_tokens WHERE expires_at<?", (now,))
