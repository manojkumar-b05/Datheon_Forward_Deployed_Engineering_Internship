# Datheon Forward Deployed Engineering Internship

Submission by Manojkumar B

| Task | Project | Folder |
|---|---|---|
| 1 | Vexora: Client Legacy Data Ingestion & Vector ETL Pipeline | [vexora/](vexora/) |

Each folder has its own README with setup steps.

# Vexora - Enterprise Document Intelligence & Vector ETL

Multi-format ingestion (PDF, CSV, Markdown) -> cleaning -> semantic chunking -> MiniLM embeddings -> ChromaDB (cosine),
with metadata filtering, **server-enforced access tiers**, user accounts (sign-up / sign-in), a live Pipeline Studio, and
real batch-ingestion benchmarks.

```
vexora/
  backend/    FastAPI + ChromaDB + SQLite   (port 8000, Swagger at /docs)
  frontend/   React + TypeScript + Vite + Tailwind (port 5173)
  scripts/    start-dev.ps1
```

## Quick start (Windows 11, PowerShell)
```powershell
# 1) Backend (once)
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-dev.txt
copy .env.example .env
pytest -q                                                       # 44 tests
python -m app.scripts.create_admin --email you@example.com --name "Your Name"   # first admin
cd ..

# 2) Frontend (once)
cd frontend; npm install; cd ..

# 3) Run both
.\scripts\start-dev.ps1          # opens two windows; then visit http://localhost:5173
```
Open http://localhost:5173 -> **Create an account** (starts at Tier 1) or sign in as your admin.
An admin promotes people on the **Users** page. Uploading needs Tier 3+, deleting and benchmarks need Tier 4.

## Access tiers
1 Public · 2 Internal · 3 Confidential · 4 Restricted. A user's tier lives in the database; search, listing,
details, the embedding map and chunk previews are all filtered by it on the server. A client may ask for a *lower* ceiling, never a higher one.

## Benchmarks (real measurements only)
Sign in as admin -> **Benchmarks** -> Run, or without the UI:
```powershell
cd backend; python -m app.benchmarking.cli --sizes 10 50 100 200 --repeats 3
```
Reports land in `backend/data/benchmarks/` (json, csv, md). The first run downloads the ~90 MB model once.

## Production notes
`npm run build` in `frontend/` produces static files in `dist/`. Behind a real domain, serve over HTTPS, set `VEXORA_SECRET_KEY`,
replace the API keys, and restrict `VEXORA_CORS_ORIGINS`. Not included: SSO, email verification/reset, 2FA.
