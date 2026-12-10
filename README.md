# QueryDesk AI – EduSarthi

EduSarthi is a textbook-grounded multilingual AI learning assistant powered by QueryDesk AI, a reusable question-answering and retrieval engine.

This is an academic prototype for college evaluation and portfolio purposes. It is not intended for commercial deployment.

## Current status

**Milestone 1 – Project Foundation:** FastAPI backend with a `GET /health` endpoint and a pytest health test.

## Setup (Windows PowerShell)

```powershell
cd C:\Projects\querydesk-ai
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run tests

```powershell
python -m pytest -v
```

## Run the server

```powershell
python -m uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/health. You should see `{"status":"ok"}`.

## Project structure

```text
querydesk-ai/
├── app/
│   ├── __init__.py
│   └── main.py
├── tests/
│   ├── __init__.py
│   └── test_health.py
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```
