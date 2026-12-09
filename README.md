# MediQuery AI

MediQuery AI is a session-isolated RAG application for understanding uploaded medical PDFs. It extracts PDF text, falls back to OCR, creates page-aware chunks and normalized embeddings, retrieves relevant context with FAISS, and asks a Groq LLM to answer only from that context.

> **Disclaimer:** Educational document-understanding tool only. It does not diagnose conditions or provide treatment advice. Public demo uploads must not contain confidential patient information.

## Architecture

```text
Browser -> FastAPI -> PDF extraction/OCR -> chunks + metadata
                  -> Sentence Transformers -> FAISS
Question -> embedding -> retrieval -> context + citations -> Groq -> answer
```

Indexes are in memory and isolated by generated session ID. Restarting the process removes documents.

## Run locally

```powers
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Set GROQ_API_KEY in .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 7860
```

Open `http://localhost:7860`.

Install Tesseract and Poppler for OCR locally.

## API

- `GET /api/health`
- `POST /api/upload` multipart fields: `session_id`, `file`
- `POST /api/chat` JSON: `session_id`, `document_ids`, `question`
- `POST /api/summarize` JSON: `session_id`, `document_ids`
- `DELETE /api/documents/{document_id}?session_id=...`

FastAPI documentation is available at `/docs`.

## Tests

```powers
pytest -q
python evaluate.py
```

Tests mock external model and LLM behavior where appropriate.

## Docker

```powers
docker build -t mediquary-ai .
docker run --rm -p 7860:7860 -e GROQ_API_KEY="$env:GROQ_API_KEY" mediquary-ai
```

The image installs Tesseract OCR and Poppler.

## Hugging Face Docker Space

1. Create a new Space with the Docker SDK.
2. Push this repository.
3. Add `GROQ_API_KEY` under Space Secrets.
4. Optional: set `GROQ_MODEL`.
5. Confirm port 7860 is exposed and `/api/health` is reachable.

The first cold start may take longer while the embedding model downloads. Storage is ephemeral: document indexes disappear when the Space restarts.

## Render free deployment

Render offers a free web-service tier. Connect the GitHub repository, choose Docker,
and deploy using `render.yaml`. Set `GROQ_API_KEY` as a Render environment secret.
Free services may spin down after inactivity and have ephemeral storage.

## Evaluation

The repository includes a synthetic retrieval dataset scaffold and commands for Retrieval Recall@K, MRR, answer relevance, context grounding, and citation correctness. Production metrics must be measured against real synthetic document sets and reported honestly; no performance claim is made.

## Known limitations

- In-memory storage; no permanent database.
- No authentication or cross-device session persistence.
- OCR quality depends on scan quality and installed language packs.
- Groq availability and rate limits affect answer generation.
- Large PDFs are limited to 10 MB.
