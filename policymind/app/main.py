from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, cast
import uuid
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.schemas import AskResponse, HealthResponse, IngestResponse, SearchRequest, Source
from app.security import verify_api_key
from app.services import (
    ensure_document_indexed,
    extractive_answer,
    ingest_file,
    list_documents,
    remove_document,
    retrieve,
)
from app.vector_store import get_client
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, cast
import uuid

from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile

from app.config import get_settings
settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI):
    # Initialize Qdrant.
    get_client()

    # Automatically index the fixed HR policy PDF.
    pdf_path = Path(settings.documents_dir) / "HR-Policy.pdf"

    if pdf_path.is_file():
        result = ensure_document_indexed(pdf_path)
        print(
            f"HR policy indexed: {result['filename']} "
            f"({result['chunks']} chunks)"
        )
    else:
        print(f"HR policy PDF not found: {pdf_path}")

    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.1",
    description=(
        "LLM-free, extractive HR policy retrieval API. Responses contain source "
        "passages rather than generated interpretations."
    ),
    lifespan=lifespan,
)

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=settings.cors_origin_list or ["*"],
#     allow_credentials=False,
#     allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
#     allow_headers=["*"],
# )

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.get("/", tags=["system"])
def root() -> Dict:
    return {
        "name": settings.app_name,
        "docs": "/docs",
        "llm_enabled": False,
    }


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health():
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        embedding_model=settings.embedding_model,
        vector_store="Qdrant",
        llm_enabled=False,
    )


@app.post(
    "/api/v1/documents",
    response_model=IngestResponse,
    tags=["documents"],
    dependencies=[Depends(verify_api_key)],
)
async def upload_document(file: UploadFile = File(...)):
    filename = Path(file.filename or "upload").name
    suffix = Path(filename).suffix.lower()
    if suffix not in {".pdf", ".txt", ".md"}:
        raise HTTPException(
            status_code=415,
            detail="Only PDF, TXT and MD files are supported.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File exceeds {} MB limit.".format(settings.max_upload_mb),
        )

    documents_directory = Path(settings.documents_dir)
    documents_directory.mkdir(parents=True, exist_ok=True)
    temporary_path = documents_directory / ".upload-{}{}".format(
        uuid.uuid4().hex, suffix
    )

    try:
        temporary_path.write_bytes(content)
        result = ingest_file(temporary_path, filename)
        return IngestResponse(**result, status="indexed")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        # Keep unexpected internal details out of the public API response.
        raise HTTPException(
            status_code=500,
            detail="Document indexing failed. Check the API server logs.",
        ) from exc
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


@app.get(
    "/api/v1/documents",
    tags=["documents"],
    dependencies=[Depends(verify_api_key)],
)
def documents():
    return {"documents": list_documents()}


@app.delete(
    "/api/v1/documents/{document_id}",
    tags=["documents"],
    dependencies=[Depends(verify_api_key)],
)
def delete_document_endpoint(document_id: str):
    if not remove_document(document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": True, "document_id": document_id}


def _retrieve_or_http_error(request: SearchRequest):
    top_k = min(request.top_k or settings.default_top_k, settings.max_top_k)
    threshold = (
        request.score_threshold
        if request.score_threshold is not None
        else settings.default_score_threshold
    )
    try:
        return retrieve(request.question, top_k, threshold)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Retrieval is temporarily unavailable. Check the API server logs.",
        ) from exc


@app.post(
    "/api/v1/search",
    tags=["retrieval"],
    dependencies=[Depends(verify_api_key)],
)
def search(request: SearchRequest):
    sources = _retrieve_or_http_error(request)
    return {
        "question": request.question,
        "count": len(sources),
        "results": sources,
    }


@app.post(
    "/api/v1/chat",
    response_model=AskResponse,
    tags=["chat"],
    dependencies=[Depends(verify_api_key)],
)
def chat(request: SearchRequest):
    sources = _retrieve_or_http_error(request)
    answer = extractive_answer(request.question, sources)
    return AskResponse(
        question=request.question,
        answer=answer,
        found=bool(sources),
        sources=cast(list[Source], sources),
        notice=(
            "LLM disabled. The response contains retrieved policy passages verbatim; "
            "it is not a generated interpretation. Check the cited source document "
            "before making HR decisions."
        ),
    )
