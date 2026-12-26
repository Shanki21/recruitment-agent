$ErrorActionPreference = "Stop"

if (-not (Test-Path ".\.venv")) {
    py -3.12 -m venv .venv
}

.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

if (-not (Test-Path ".env")) {
    Copy-Item .env.example .env
    Write-Host "Created .env from .env.example. Add your OpenRouter key or set EXTRACTION_MODE=local."
}

python scripts/generate_demo_resumes.py
python -m services.resume_rag
pytest -q
streamlit run app.py
