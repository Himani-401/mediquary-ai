import logging
import mimetypes
import re
import uuid
from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.document_processing import extract_pdf, chunk_text
from app.vector_store import SessionStore
from app.llm import generate_answer, summarize_document
from app.models import ChatRequest, ChatResponse, Citation, SummarizeRequest, UploadResponse, HealthResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("mediquary")

app = FastAPI(title="MediQuery AI", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

store = SessionStore()


def sanitize_filename(filename: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    return name[:200] or "document.pdf"


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse("static/index.html")


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/api/health", response_model=HealthResponse)
async def health():
    components = {
        "api": "available",
        "vector_store": "available",
        "groq": "configured" if settings.groq_api_key else "missing_api_key",
        "ocr": "available",
    }
    return HealthResponse(status="healthy", components=components)


@app.post("/api/upload", response_model=UploadResponse)
async def upload_pdf(
    session_id: str = Form(...),
    file: UploadFile = File(...),
):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", session_id):
        raise HTTPException(status_code=400, detail="Invalid session ID.")
    filename = sanitize_filename(file.filename or "document.pdf")
    mime = file.content_type or mimetypes.guess_type(filename)[0]
    if not filename.lower().endswith(".pdf") or mime not in ("application/pdf", "application/x-pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="The PDF exceeds the 10 MB size limit.")
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded PDF is empty.")

    try:
        pages, page_count = extract_pdf(data, filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Unexpected PDF extraction failure")
        raise HTTPException(status_code=422, detail="The PDF could not be processed.")

    if not pages:
        raise HTTPException(status_code=422, detail="No readable text or OCR text was found in the PDF.")

    chunks = []
    for page in pages:
        for text in chunk_text(page["text"], settings.chunk_size, settings.chunk_overlap):
            chunks.append({"text": text, "page_number": page["page_number"]})
    if not chunks:
        raise HTTPException(status_code=422, detail="No usable text chunks could be created.")

    try:
        document_id = store.add_document(
            session_id,
            filename,
            pages,
            chunks,
            settings.embedding_model,
        )
    except Exception:
        logger.exception("Document indexing failure")
        raise HTTPException(status_code=503, detail="Document embeddings or FAISS indexing failed.")

    return UploadResponse(
        document_id=document_id,
        filename=filename,
        page_count=page_count,
        chunk_count=len(chunks),
    )


def _to_citations(chunks: list[dict]) -> list[Citation]:
    return [
        Citation(
            document_id=chunk["document_id"],
            filename=chunk["filename"],
            page=chunk["page_number"],
            excerpt=chunk["text"][:500],
        )
        for chunk in chunks
    ]


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    for document_id in request.document_ids:
        if not store.get_document(request.session_id, document_id):
            raise HTTPException(status_code=404, detail="Document not found in this session.")

    try:
        chunks = store.search(
            request.session_id,
            request.question,
            request.document_ids,
            settings.embedding_model,
            settings.retrieval_k,
        )
    except Exception:
        logger.exception("FAISS retrieval failure")
        raise HTTPException(status_code=503, detail="Relevant document context could not be retrieved.")

    if not chunks:
        return ChatResponse(
            answer="The uploaded document does not contain information that can answer this question.",
            citations=[],
            excerpts=[],
        )
    try:
        answer = await generate_answer(request.question, chunks)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except TimeoutError:
        raise HTTPException(status_code=504, detail="The language model timed out.")
    except Exception:
        logger.exception("LLM generation failure")
        raise HTTPException(status_code=502, detail="The language model request failed.")

    citations = _to_citations(chunks)
    return ChatResponse(answer=answer, citations=citations, excerpts=citations)


@app.post("/api/summarize", response_model=ChatResponse)
async def summarize(request: SummarizeRequest):
    for document_id in request.document_ids:
        if not store.get_document(request.session_id, document_id):
            raise HTTPException(status_code=404, detail="Document not found in this session.")
    chunks = store.get_document_chunks(request.session_id, request.document_ids)
    if not chunks:
        raise HTTPException(status_code=404, detail="No document content is available to summarize.")
    try:
        answer = await summarize_document(chunks[:25])
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except TimeoutError:
        raise HTTPException(status_code=504, detail="The language model timed out.")
    except Exception:
        logger.exception("Summary generation failure")
        raise HTTPException(status_code=502, detail="The language model request failed.")
    return ChatResponse(answer=answer, citations=_to_citations(chunks[:25]), excerpts=_to_citations(chunks[:25]))


@app.delete("/api/documents/{document_id}")
async def delete_document(document_id: str, session_id: str):
    if not store.delete_document(session_id, document_id):
        raise HTTPException(status_code=404, detail="Document not found in this session.")
    return {"status": "deleted", "document_id": document_id}
