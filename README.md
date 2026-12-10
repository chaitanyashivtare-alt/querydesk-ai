# QueryDesk AI – EduSarthi

EduSarthi is a textbook-grounded multilingual AI learning assistant powered by QueryDesk AI, a reusable question-answering and retrieval engine.

This is an academic prototype for college evaluation and portfolio purposes. It is not intended for commercial deployment.

## Current status

- **Milestone 1 – Project Foundation:** FastAPI backend with a `GET /health` endpoint and a pytest health test. Complete.
- **Milestone 2 – Textbook Ingestion:** PDF extraction, cleaning, chunking and JSON output with page and chapter metadata. In progress.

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

## Ingest a textbook PDF

Use only textbook PDFs you are permitted to use. Keep them outside the repository (for example `C:\Books\`). Never commit PDFs or generated data.

```powershell
python -m querydesk.ingestion "C:\Books\science_part1.pdf"
```

This writes two files:

```text
data\processed\science_part1\pages.json   # one record per page: text and chapter
data\processed\science_part1\chunks.json  # chunks with source, chapter, page and chunk ID
```

Options:

| Option | Default | Meaning |
|---|---|---|
| `--out` | `data/processed` | Output folder |
| `--chunk-size` | `1000` | Maximum characters per chunk |
| `--chunk-overlap` | `150` | Characters shared by neighbouring chunks |
| `--chapter-number` | detected | Use this chapter number for every page instead of detecting headings |
| `--chapter-title` | none | Chapter title to use with `--chapter-number` |

Example with custom settings:

```powershell
python -m querydesk.ingestion "C:\Books\science_part1.pdf" --chunk-size 800 --chunk-overlap 100
```

### Inspect the output

```powershell
Get-Content data\processed\science_part1\chunks.json -TotalCount 40
```

or open the file in VS Code.

### Notes on the output

- `page_number` is the physical page number in the PDF, not the number printed on the textbook page.
- Chapter detection looks for a line starting with `Chapter <number>` in the first five lines of a page. Pages after a heading keep that chapter until the next heading. If your textbook uses a different heading style, pass `--chapter-number` for each file.
- Chunks are created per page, so each chunk maps to one page for citations. Text at the end of one page does not continue into the next page's chunks.

## Project structure

```text
querydesk-ai/
├── app/
│   ├── __init__.py
│   └── main.py                  # FastAPI app with GET /health
├── querydesk/
│   ├── __init__.py
│   └── ingestion/               # Reusable ingestion pipeline (no LLM, no embeddings)
│       ├── __init__.py
│       ├── __main__.py          # Command-line entry point
│       ├── chapters.py          # Chapter heading detection
│       ├── chunk.py             # Overlapping chunking
│       ├── clean.py             # Conservative text cleaning
│       ├── extract.py           # PyMuPDF page text extraction
│       ├── models.py            # PageRecord and ChunkRecord
│       └── pipeline.py          # PDF -> pages -> chunks -> JSON
├── tests/
│   ├── __init__.py
│   ├── test_health.py
│   ├── test_clean.py
│   ├── test_chunk.py
│   ├── test_chapters.py
│   └── test_ingestion_pipeline.py   # Builds its own small PDF; no real textbook
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```
