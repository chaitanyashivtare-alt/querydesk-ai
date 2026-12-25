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

## Run the web app

You need two terminals, both in `C:\Projects\querydesk-ai`, and Ollama running with the model downloaded.

Terminal 1, the backend:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload
```

Terminal 2, the chat screen. Install Node.js LTS from nodejs.org first, if it isn't installed:

```powershell
cd C:\Projects\querydesk-ai\frontend
npm install
npm run dev
```

Open the address that `npm run dev` prints (usually http://localhost:5173). The first question can take a minute while the model loads.

The backend reads these settings from environment variables, with the defaults shown: `EDUSARTHI_CHUNKS` (`data/processed/sci/chunks.json`), `EDUSARTHI_VECTORS` (`data/processed/sci/vectors_e5.json`), `EDUSARTHI_OLLAMA_MODEL` (`llama3.2:3b`), `EDUSARTHI_TOP_K` (`5`).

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
- **Lesson detection:** the pipeline first looks for a contents page (a page with lines like `1. Gravitation.........1`). Body headings count as lessons only when both the number and the title match an entry in that list. Numbered exercise questions such as `1. What is matter?` are ignored. The `lessons_in_contents` and `lessons_matched_in_body` fields in `pages.json` show what was found, and the command prints any contents lesson that was not found in the body.
- If there is no contents page, the pipeline looks for `Chapter <number>` headings in the first five lines of each page instead.
- Pages after a heading keep that lesson or chapter until the next heading. To force one label for the whole file, pass `--chapter-number` (and optionally `--chapter-title`).
- Lesson headings must be on one line, with the title on the same line as the number. If a heading is split across two lines in the PDF, it won't be matched and the command will list it under "Not found in body".
- Chunks are created per page, so each chunk maps to one page for citations. Text at the end of one page does not continue into the next page's chunks.

## Create embeddings (one time per textbook and model)

The default model is `intfloat/multilingual-e5-large`. It's the best result we've measured for this textbook, but it's a 1.5 GB download (2.25 GB on disk), and embedding takes several minutes on a laptop.

```powershell
python -m querydesk.retrieval.build_embeddings --chunks data\processed\sci\chunks.json --model intfloat/multilingual-e5-large --out data\processed\sci\vectors_e5.json
```

This writes `data\processed\sci\vectors_e5.json`. The first run downloads the model, which needs internet access. Later runs use the copy in `data\model_cache`.

A smaller alternative is `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (252 MB). Build it to a different file, for example `--out data\processed\sci\vectors_minilm.json`, and pass that file with `--vectors`.

## Search the chunks

```powershell
python -m querydesk.retrieval "kinetic energy" --top-k 5
python -m querydesk.retrieval "kinetic energy" --mode bm25
python -m querydesk.retrieval "kinetic energy" --mode semantic
python -m querydesk.retrieval "kinetic energy" --vectors data\processed\sci\vectors_minilm.json
```

Modes:
- `bm25`: keyword matching only. No model needed.
- `semantic`: meaning-based matching only. Needs a vectors file.
- `hybrid` (default): both results combined by rank. Needs a vectors file.

The default vectors file is `data\processed\sci\vectors_e5.json`. The model name is stored inside that file, so search always uses the same model that built the vectors.

Each result shows its score, physical page, lesson and chunk ID, followed by the start of the chunk text. Searching after the model is downloaded needs no internet access and no API key.

## Ask a question (answers with citations)

Answers are written by a local model run by [Ollama](https://ollama.com), so no text leaves your computer. Install Ollama, open it once, then download the model:

```powershell
ollama pull llama3.2:3b
python -m querydesk.answering "How were elements arranged in the periodic table?" --model llama3.2:3b
```

The answer cites the passages it used, like `[S1]`, and the `Sources:` list gives the lesson and page for each one. If the textbook passages don't contain the answer, the program says so and gives no sources. The model is told to answer only from the retrieved passages, and an answer that cites no passage is rejected.

If you see "Ollama is not running", start the Ollama app and try again.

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
