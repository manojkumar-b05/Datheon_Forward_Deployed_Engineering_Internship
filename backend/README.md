# Vexora - Backend

## Setup (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-dev.txt
copy .env.example .env
pytest -q                       # 37 tests, uses a fake model (no download needed)
python sample_data\generate_samples.py   # optional: regenerates the sample PDF
uvicorn app.main:app --port 8000          # no --reload while benchmarking, ONE worker
```
Swagger UI: http://localhost:8000/docs  (click Authorize-less: add header `X-API-Key: admin-key`).

## API keys -> clearance (change in .env)
viewer-key=1 public, analyst-key=2 internal, manager-key=3 confidential, admin-key=4 restricted.
Upload/patch: tier>=3. Delete/benchmark run: tier 4. Search/list: any key, always capped at your tier.

## Real benchmark (CLI, no server needed)
```powershell
python -m app.benchmarking.cli --sizes 10 50 100 200 --repeats 3
```
Reports (json/csv/md) are written to `data\benchmarks\`. First run downloads the ~90 MB model once.
