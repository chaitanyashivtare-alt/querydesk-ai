# QueryDesk AI – EduSarthi

EduSarthi is a textbook-grounded learning assistant for Class 10 students. A student asks a question, and the app finds the relevant passages in the textbook and writes an answer from them, with page citations. If the textbook doesn't cover the question, it says so.

QueryDesk AI is the reusable engine underneath: ingestion, retrieval, and cited answering, with no textbook-specific code.

This is an academic prototype for college evaluation and portfolio purposes. It is not intended for commercial deployment.

## How it works

1. **Ingest:** a textbook PDF is split into pages and overlapping chunks. Each chunk keeps its page number and lesson.
2. **Retrieve:** a question is matched against the chunks with keyword search (BM25) and meaning-based search (multilingual E5 embeddings), combined by rank.
3. **Answer:** the top passages go to a local language model (Qwen 2.5 7B through Ollama). The model must answer only from those passages and cite them as `[S1]`, `[S2]`. An answer without a valid citation is rejected.

Everything runs on the student's own computer. No text is sent to an external service.

## Status

| Milestone | Status |
|---|---|
| 1. Project foundation (FastAPI, health check, tests) | Complete |
| 2. Textbook ingestion (PDF, lessons, chunks) | Complete (English Science book; a Marathi History book also ingests) |
| 3. Retrieval (BM25, embeddings, hybrid, evaluation) | Complete |
| 4. Answering with citations and a local model | Complete |
| 5. React chat screen | Complete |
| 6. Advanced features | In progress: chapter quizzes (experimental, not yet reliable), Marathi answers (not yet reliable) |

On the 12 evaluation questions for the Science book, the current model gives correct, cited answers for 10. The other two cite a nearby page. See [Check answer quality](#check-answer-quality).

## Setup (Windows PowerShell)

Install Python 3.13, Git, Node.js LTS, and [Ollama](https://ollama.com). Then:

```powershell
cd C:\Projects\querydesk-ai
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
ollama pull qwen2.5:7b
```

The model download is about 4.7 GB. Open the Ollama app once before asking questions.

## Run the tests

```powershell
python -m pytest -v
```

## Run the chat app

You need two terminals, both in `C:\Projects\querydesk-ai`. Ollama must be running.

Terminal 1, the backend:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload
```

Terminal 2, the chat screen:

```powershell
cd C:\Projects\querydesk-ai\frontend
npm install
npm run dev
```

Open the address that `npm run dev` prints (usually http://localhost:5173). The first question can take a minute while the embedding model loads.

To test the API directly, open http://127.0.0.1:8000/docs. This page lists `POST /ask`, `GET /lessons`, and `GET /quiz/{lesson_number}`.

Always start the server with `python -m uvicorn`, not plain `uvicorn`. The plain command can pick up a different Python that lacks the project's packages.

## Prepare a textbook

Use only textbooks you are permitted to use. Keep the PDFs outside the repository (for example `C:\Books\`). Never commit PDFs or generated data.

### 1. Ingest the PDF

```powershell
python -m querydesk.ingestion "C:\Books\science.pdf"
```

This writes `pages.json` and `chunks.json` to a folder named after the PDF, for example `data\processed\science\`. The command prints how many lessons were found in the contents page and how many matched in the body. Marathi and Devanagari digits are recognised for lesson numbers.

Options:

| Option | Default | Meaning |
|---|---|---|
| `--out` | `data/processed` | Output folder |
| `--chunk-size` | `1000` | Maximum characters per chunk |
| `--chunk-overlap` | `150` | Characters shared by neighbouring chunks |
| `--chapter-number` | detected | Use this chapter number for every page |
| `--chapter-title` | none | Chapter title to use with `--chapter-number` |

Notes on the output:

- `page_number` is the physical page in the PDF, not the number printed on the textbook page.
- Lesson headings are found by matching the number and title against the contents page. A heading split across two lines in the PDF won't match, and the command lists it under "Not found in body".
- Each chunk belongs to one page, so every citation points to one page.

### 2. Build the embeddings

The default model is `intfloat/multilingual-e5-large`, a 1.5 GB download. Embedding a textbook takes several minutes on a laptop.

```powershell
python -m querydesk.retrieval.build_embeddings --chunks data\processed\science\chunks.json --model intfloat/multilingual-e5-large --out data\processed\science\vectors_e5.json
```

The first run downloads the model and needs internet access. Later runs use the copy in `data\model_cache`.

### 3. Point the app at the book

The backend reads these settings from environment variables. The defaults expect the Science book in `data\processed\sci\`:

| Variable | Default |
|---|---|
| `EDUSARTHI_CHUNKS` | `data/processed/sci/chunks.json` |
| `EDUSARTHI_VECTORS` | `data/processed/sci/vectors_e5.json` |
| `EDUSARTHI_OLLAMA_MODEL` | `qwen2.5:7b` |
| `EDUSARTHI_TOP_K` | `5` |

To use another book, set the first two variables in the same PowerShell window before starting the server:

```powershell
$env:EDUSARTHI_CHUNKS = "data\processed\science\chunks.json"
$env:EDUSARTHI_VECTORS = "data\processed\science\vectors_e5.json"
```

## Command-line tools

Search the chunks without the language model:

```powershell
python -m querydesk.retrieval "kinetic energy" --top-k 5
python -m querydesk.retrieval "kinetic energy" --mode bm25
python -m querydesk.retrieval "kinetic energy" --mode semantic
```

`bm25` needs no model. `semantic` and `hybrid` (the default) need the vectors file.

Ask one question from the command line:

```powershell
python -m querydesk.answering "How were elements arranged in the periodic table?" --model qwen2.5:7b
```

The answer prints with its `Sources:` list, giving the lesson and page for each passage used.

## Check answer quality

The evaluation folder holds question sets with the pages where each answer is written:

- `evaluation\questions.json`: 12 questions on the Science book.
- `evaluation\questions_paraphrased.json`: plain-language versions for retrieval testing.

Run the answer checker, which goes through the same path as the web app:

```powershell
python -m app.evaluate_answers --questions evaluation\questions.json
```

Each question is marked `OK`, `WRONG PAGE`, `NOT FOUND` or `EMPTY`. A run takes a while with the 7B model. Some expected pages were estimated, so check a `WRONG PAGE` result against the book before deciding the model is at fault.

## Quizzes (experimental)

`GET /quiz/{lesson_number}?count=3` asks the model for multiple-choice questions from one lesson. The code checks the format of every question, but it can't check that the marked answer is correct. Treat quiz output as a draft until it has been checked by a person.

## Settings and privacy

- Student questions and textbook text stay on the computer. The local model is run by Ollama.
- Textbook PDFs, chunks, vectors and model downloads are excluded from Git (see `.gitignore`).
- PyMuPDF is licensed under AGPL-3.0 (or a commercial licence). That's fine for this academic repository, but not for a hosted service.
- Check the licence of any textbook before using it.

## Project structure

```text
querydesk-ai/
├── app/
│   ├── main.py                  # FastAPI routes: /health, /ask, /lessons, /quiz
│   ├── service.py               # Loads the chunks, vectors and model; answers questions
│   └── evaluate_answers.py      # Answer checker for the evaluation questions
├── querydesk/
│   ├── ingestion/               # PDF -> pages -> chunks (no model needed)
│   │   ├── __main__.py          # Command-line entry point
│   │   ├── chapters.py          # Chapter heading detection
│   │   ├── chunk.py             # Overlapping chunking
│   │   ├── clean.py             # Text cleaning
│   │   ├── extract.py           # PyMuPDF page text extraction
│   │   ├── lessons.py           # Lesson detection from the contents page
│   │   ├── models.py            # PageRecord and ChunkRecord
│   │   ├── pipeline.py          # Runs the whole ingestion
│   │   └── text_digits.py       # Marathi and Hindi digits to ASCII
│   ├── retrieval/               # BM25, embeddings, hybrid search, evaluation
│   │   ├── bm25.py
│   │   ├── build_embeddings.py
│   │   ├── embeddings.py        # fastembed wrapper (E5 and MiniLM)
│   │   ├── evaluate.py
│   │   ├── hybrid.py            # Reciprocal rank fusion
│   │   ├── search.py
│   │   ├── semantic.py
│   │   ├── store.py
│   │   └── vector_store.py
│   ├── answering/               # Prompt, cited answers, local model client
│   │   ├── answer.py            # Citation checks and fallback
│   │   ├── llm.py               # Model interface
│   │   ├── ollama.py            # Calls Ollama on this computer
│   │   ├── prompt.py            # Instructions and source formatting
│   │   └── __main__.py
│   └── quiz/
│       └── generate.py          # Quiz generation and validation (experimental)
├── frontend/                    # React + Vite + Tailwind chat screen
│   ├── src/App.jsx
│   ├── src/api.js
│   └── src/components/Message.jsx
├── evaluation/                  # Question sets for checking retrieval and answers
├── tests/                       # Pytest tests; the API tests need FastAPI and httpx
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```
