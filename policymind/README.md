# PolicyMind — LLM-free HR Policy Retrieval API

PolicyMind indexes HR policy documents and returns the most relevant source passages through a REST API. It is based on the uploaded `hr_policy_rag.ipynb` notebook:

- Embeddings: `BAAI/bge-small-en-v1.5`
- Vector store: Qdrant
- PDF extraction: PyMuPDF
- Chunking: heading-aware, 1,800-character chunks with 250-character overlap by default
- API: FastAPI
- **No LLM, no prompt-based generation, no Laya, no Qwen model**

## What "pure RAG" means in this version

This is a retrieval-only / extractive RAG implementation. It embeds the user's question, retrieves similar indexed passages, and returns those passages verbatim with source filename, page number, chunk ID and similarity score.

It does **not** synthesize a new natural-language answer, infer policy eligibility, calculate leave balances, or resolve contradictions. This is intentional: the API does not invent an HR answer. Your UI should display the passages as evidence and tell users to consult the cited policy.

## Features

- Upload multiple PDF, TXT and Markdown files.
- Extract text per PDF page and preserve page metadata.
- Section-aware chunking with configurable overlap.
- Normalized BGE embeddings and Qdrant cosine similarity search.
- Search endpoint returns ranked evidence.
- Chat endpoint returns an extractive response plus structured sources.
- List and delete indexed documents.
- Optional API-key authentication using `X-API-Key`.
- CORS configuration for your Nuxt/Vue frontend.
- Persistent local Qdrant support and Qdrant Cloud URL support.
- Swagger UI at `/docs`.

## Project layout

```text
policymind/
├── app/
│   ├── main.py            # FastAPI routes
│   ├── config.py          # Environment configuration
│   ├── schemas.py         # API request/response schemas
│   ├── security.py        # Optional API-key check
│   ├── extraction.py      # PDF/TXT/MD extraction
│   ├── chunking.py        # Page-aware chunking
│   ├── embeddings.py      # BGE embedding model
│   ├── vector_store.py    # Qdrant operations
│   └── services.py        # Ingestion and retrieval logic
├── data/
│   ├── documents/         # Runtime manifest / temporary uploads
│   └── qdrant/            # Local Qdrant database
├── scripts/smoke_test.py
├── requirements.txt
├── .env.example
├── render.yaml
├── Dockerfile
└── README.md
```

## Requirements

- Python 3.10 or 3.11 recommended.
- Internet access on first start to download the BGE embedding model.
- RAM sufficient for PyTorch + the embedding model. The first startup is slower while the model downloads and loads.
- No GPU is required; inference runs on CPU.

## Run locally (Windows PowerShell)

```powershell
# 1. Extract the ZIP and enter the project directory
cd policymind

# 2. Create a virtual environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install packages
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Create local environment file
Copy-Item .env.example .env

# 5. Start the API
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

On macOS/Linux, create and activate the venv with:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open:
- API docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

The model downloads on first request/startup. Allow time and disk space for the Hugging Face model cache.

## Index HR documents

Use Swagger UI (`/docs`) and call `POST /api/v1/documents` with a PDF, TXT or MD file.

Or use curl:

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/documents" \
  -F "file=@./employee_handbook.pdf"
```

If `API_KEY` is configured, include:

```bash
-H "X-API-Key: YOUR_API_KEY"
```

List indexed files:

```bash
curl "http://127.0.0.1:8000/api/v1/documents"
```

Delete an indexed file:

```bash
curl -X DELETE "http://127.0.0.1:8000/api/v1/documents/DOCUMENT_ID"
```

### Scanned PDFs

PyMuPDF extracts the text layer from PDFs. It does not OCR image-only scanned pages. Such files return a clear "no extractable text" error. OCR can be added as a separate ingestion stage if your source documents need it.

## API contract for your Nuxt/Vue frontend

Base URL locally: `http://localhost:8000`

### `GET /health`

No authentication required.

Example:
```json
{
  "status": "ok",
  "app": "PolicyMind API",
  "embedding_model": "BAAI/bge-small-en-v1.5",
  "vector_store": "Qdrant",
  "llm_enabled": false
}
```

### `POST /api/v1/chat`

Request:
```json
{
  "question": "How many days of annual leave are provided?",
  "top_k": 5,
  "score_threshold": 0.35
}
```

Response:
```json
{
  "question": "How many days of annual leave are provided?",
  "answer": "[1. employee_handbook.pdf, page 8]\\n...retrieved policy passage...",
  "found": true,
  "mode": "extractive_retrieval",
  "sources": [
    {
      "document_id": "document-id",
      "filename": "employee_handbook.pdf",
      "page": 8,
      "chunk_id": "4",
      "score": 0.7132,
      "text": "The original passage from the policy..."
    }
  ],
  "notice": "LLM disabled. The response contains retrieved policy passages verbatim; it is not a generated interpretation. Check the cited source document before making HR decisions."
}
```

### `POST /api/v1/search`

Same request body as chat. Returns `{ question, count, results }` without assembling an answer string.

### `POST /api/v1/documents`

Multipart form upload. Form field name is `file`. Supported: `.pdf`, `.txt`, `.md`.

### `GET /api/v1/documents`

Returns indexed document metadata.

### `DELETE /api/v1/documents/{document_id}`

Removes all vectors for that document and removes it from the manifest.

## Frontend integration (Nuxt 3 / Vue)

Set runtime config in your Nuxt app. Do not expose a privileged API key in a public browser bundle. For a public demo, either leave API_KEY empty (and protect uploads separately) or proxy requests through a Nuxt server route that reads the key from a server-only environment variable.

Example `.env` in Nuxt:
```env
NUXT_PUBLIC_POLICYMIND_API_BASE=https://YOUR-API.onrender.com
```

Example composable `composables/usePolicyMind.ts`:

```ts
type PolicySource = {
  document_id: string
  filename: string
  page: number | null
  chunk_id: string
  score: number
  text: string
}

type PolicyAnswer = {
  question: string
  answer: string
  found: boolean
  mode: string
  sources: PolicySource[]
  notice: string
}

export const usePolicyMind = () => {
  const config = useRuntimeConfig()

  const ask = async (question: string) => {
    return await $fetch<PolicyAnswer>(
      `${config.public.policyMindApiBase}/api/v1/chat`,
      {
        method: 'POST',
        headers: {
          // Only use this in a server-side Nuxt route if API_KEY is enabled.
          // Never hard-code a secret in client-side code.
        },
        body: { question, top_k: 5, score_threshold: 0.35 }
      }
    )
  }

  return { ask }
}
```

Configure `nuxt.config.ts`:
```ts
export default defineNuxtConfig({
  runtimeConfig: {
    public: {
      policyMindApiBase: process.env.NUXT_PUBLIC_POLICYMIND_API_BASE
    }
  }
})
```

For the `chat-vue-template.nuxt.dev` interface, connect its chat submit handler to `ask(question)`. Render `answer` as the retrieved text and render each `sources[]` entry as a citation card showing filename, page and score. The template's exact component names may differ; keep the API integration in a composable so it is independent of the chat UI.

## Render deployment

### Important cost / persistence note

This repository's `render.yaml` provisions a **Starter** web service with a persistent disk. A persistent disk is not available on Render's free web service. Therefore, this exact persistent-disk deployment is **not a free-tier deployment**.

For a no-cost Render web service, use a remote persistent Qdrant instance (for example, Qdrant Cloud if its current plan suits your data) and remove the `disk` block from `render.yaml`; set `QDRANT_URL` and `QDRANT_API_KEY` as environment variables. Confirm current provider quotas and pricing before relying on a free tier.

### Deploy

1. Push this folder to a GitHub repository.
2. In Render, choose **New → Blueprint** and select that repository.
3. Review the `render.yaml` plan and disk configuration.
4. Set `CORS_ORIGINS` to the exact deployed Nuxt frontend origin, e.g. `https://your-frontend.example`.
5. Deploy and wait for the health check to pass.
6. Copy the generated `API_KEY` from Render environment settings if you enable authentication.
7. Test `https://YOUR-SERVICE.onrender.com/health` and `.../docs`.

### Model and startup considerations

- BGE-small is much smaller than a generative LLM, but it still loads PyTorch and may need more memory than a very small free instance provides.
- The first boot downloads model weights; later boots can use the local Hugging Face cache only if it persists.
- Render free instances sleep when idle and do not provide a persistent disk. They are not suitable for a local Qdrant database that must survive restarts.
- The persistent disk and Starter plan in the supplied Blueprint incur charges. Check Render's current pricing before deploying.

## Configuration

| Variable | Purpose |
|---|---|
| `API_KEY` | Optional shared API key for `/api/v1/*` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `EMBEDDING_MODEL` | Sentence-transformers embedding model |
| `QDRANT_URL` | Remote Qdrant URL; if empty, local Qdrant path is used |
| `QDRANT_API_KEY` | Remote Qdrant credential |
| `QDRANT_PATH` | Local Qdrant data directory |
| `DOCUMENTS_DIR` | Runtime manifest/temp directory |
| `CHUNK_SIZE` | Chunk size in characters |
| `CHUNK_OVERLAP` | Overlap in characters |
| `DEFAULT_TOP_K` | Default number of retrieved passages |
| `DEFAULT_SCORE_THRESHOLD` | Initial cosine similarity threshold; tune on your data |
| `MAX_UPLOAD_MB` | Upload limit |

## Security and production notes

- Set a strong `API_KEY` before exposing document upload/delete endpoints.
- Do not put a secret API key in client-side Nuxt code. Use a Nuxt server API proxy for authenticated requests.
- Restrict CORS to your deployed frontend domain.
- Keep confidential HR policy files in storage with appropriate access controls.
- Add user authentication/authorization if different organizations or roles have different policy access. This starter does not implement tenant isolation.
- Similarity scores are ranking signals, not calibrated probabilities or proof that a passage answers a question.
- Evaluate retrieval using a test set of real HR questions and known relevant pages before production use.

## Smoke test

With the API running:
```bash
python -m pip install requests
python scripts/smoke_test.py
```

## License

Add the license appropriate for your project before public distribution.
