# Schengen Visa AI Assistant

An AI-powered Q&A and document review assistant for Schengen visa applications. Answers are sourced from the European Commission's official website and admin-uploaded PDFs, powered by Claude AI.

![EU Design](https://img.shields.io/badge/design-EU%20blue%20%23003F8A-003F8A?style=flat-square) ![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688?style=flat-square&logo=fastapi) ![SvelteKit](https://img.shields.io/badge/frontend-SvelteKit-FF3E00?style=flat-square&logo=svelte) ![Claude](https://img.shields.io/badge/AI-Claude%20Sonnet-6B2FBF?style=flat-square)

---

## Features

- **AI Q&A** — Ask anything about Schengen visas; answers drawn from official EU sources and uploaded PDFs
- **Document review** — Upload your application documents and get an AI-generated completeness checklist
- **Multilingual** — Full UI + AI responses in English, Español, Français, and हिन्दी
- **Admin panel** — Upload/delete PDFs that expand the knowledge base
- **Visual test runner** — 4 test suites (FAQ, Retry Logic, Intent Detection, Doc Review) with live SSE streaming
- **Vercel-ready** — SvelteKit frontend deploys to Vercel; FastAPI backend runs anywhere

---

## Architecture

```
Browser
  │
  ├── SvelteKit (localhost:5173)        ← UI layer, Vercel-deployable
  │     ├── /                           Chat UI
  │     ├── /admin                      Admin panel (PDF upload/delete)
  │     ├── /review                     Document review page
  │     ├── /tests                      Visual test runner
  │     └── /api/*                      Proxy routes → FastAPI backend
  │
  └── FastAPI (localhost:8000)          ← Business logic + AI
        ├── POST /api/ask               Q&A with Claude
        ├── POST /api/review            Document checklist review
        ├── POST /api/upload            Admin PDF upload
        ├── GET  /api/documents         List knowledge base documents
        ├── DELETE /api/documents/{n}   Remove a document
        ├── POST /api/admin/login       Admin auth → session token
        ├── GET  /api/tests/cases       Test case definitions (by suite)
        ├── GET  /api/tests/run         FAQ tests via SSE
        ├── GET  /api/tests/run-unit    Retry/Intent tests via SSE (no API calls)
        └── GET  /api/tests/run-review  Doc review tests via SSE
              │
              └── Anthropic API  →  claude-sonnet-4-6
```

---

## Stack

| Layer | Tech |
|---|---|
| Backend | Python 3.9+, FastAPI, Uvicorn |
| AI | Anthropic Claude (`claude-sonnet-4-6`) |
| PDF extraction | pdfplumber |
| EU content | httpx + BeautifulSoup4 (cached per session) |
| Frontend | SvelteKit 5 (Svelte runes), TypeScript |
| Deployment | Vercel (frontend) + any Python host (backend) |
| Testing | pytest, unittest.mock, visual SSE runner |

---

## Getting Started

### 1. Backend

```bash
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...
export ADMIN_PASSWORD=your-password   # default: admin

python3 -m uvicorn app:app --reload --port 8000
```

### 2. SvelteKit Frontend

```bash
cd frontend
cp .env.example .env        # points to http://localhost:8000
npm install
npm run dev                 # http://localhost:5173
```

### URLs

| URL | Description |
|---|---|
| `http://localhost:5173` | Chat UI |
| `http://localhost:5173/admin` | Admin panel |
| `http://localhost:5173/review` | Document review |
| `http://localhost:5173/tests` | Visual test runner |
| `http://localhost:8000/tests` | Legacy test runner (FastAPI-served) |

---

## Document Review

Navigate to `/review` to upload your visa application documents (passport, bank statements, travel insurance, etc.). Claude reads them in memory, checks them against the official Schengen requirements, and returns a structured checklist showing what's present, what's missing, and any concerns.

**Privacy:** Uploaded files are held only in memory during the review. They are never written to disk and are discarded immediately after Claude generates the report. No personal data is stored.

---

## Multilingual Support

The app supports **4 languages** selectable from the sidebar dropdown. Switching language translates:

- All UI labels (topics, suggestions, header, disclaimer)
- Topic chip questions sent to the AI
- AI responses (Claude responds entirely in the selected language)
- Test runner prompts and UI

| Code | Language |
|---|---|
| `en` | English |
| `es` | Español |
| `fr` | Français |
| `hi` | हिन्दी |

---

## Test Runner

Navigate to `/tests` to run all test suites in the browser with live per-test results streamed via SSE.

### Suites

| Suite | Cases | Description | Speed |
|---|---|---|---|
| **FAQ** | 15 | Sends real visa questions to Claude, checks keyword presence | ~30s (AI calls) |
| **Retry Logic** | 8 | Mocks Anthropic client to verify retry/backoff/fail-fast behaviour | < 1s |
| **Intent Detection** | 14 | Runs regex patterns against sample phrases in 4 languages | < 1s |
| **Doc Review** | 7 | Calls the full review pipeline with `checklist.pdf` | ~2–3 min (AI calls) |

Retry Logic and Intent Detection use mocking — no API tokens consumed.

### Running via pytest

```bash
# Against SvelteKit frontend (default — both servers must be running)
python3 -m pytest tests/ -v -s

# Against FastAPI backend directly
TEST_TARGET=fastapi python3 -m pytest tests/ -v -s

# Individual suites
python3 -m pytest tests/test_retry.py -v
python3 -m pytest tests/test_intent.py -v
python3 -m pytest tests/test_review.py -v -s   # requires ANTHROPIC_API_KEY
```

---

## Admin Panel

Navigate to `/admin` and log in with `ADMIN_PASSWORD` (default: `admin`).

- Upload PDFs that extend the knowledge base (stored in `data/uploads/`)
- Delete existing documents
- View all indexed documents

The admin password is validated server-side; a session token is returned and stored in the browser. The `X-Admin-Token` header is required for upload and delete routes.

---

## Project Structure

```
app.py                    # FastAPI backend — all routes + AI logic
evaluator.py              # Keyword/forbidden-content evaluation helpers
pytest.ini                # pytest configuration
data/
  faq_test_cases.json     # 15 FAQ test cases with translations (EN/ES/FR/HI)
  checklist.pdf           # Sample document for review tests
  uploads/                # Admin-uploaded PDFs (gitignored)
src/agent.py              # get_response() wrapper for pytest
tests/
  test_agent.py           # FAQ pytest parametrized suite
  test_retry.py           # Retry logic unit tests (mocked)
  test_intent.py          # Intent detection regex tests
  test_review.py          # Document review integration tests
static/                   # Legacy FastAPI HTML pages (chat, admin, tests)

frontend/
  src/
    routes/
      +page.svelte              # Chat UI
      admin/+page.svelte        # Admin console
      review/+page.svelte       # Document review page
      tests/
        +page.svelte            # Visual test runner (4 suite tabs)
        +page.server.ts         # Loads all 4 test suites at SSR time
      api/
        chat/                   # POST proxy → /api/ask
        documents/              # GET/DELETE proxy → /api/documents
        review/                 # POST proxy → /api/review
        admin/login/            # POST proxy → /api/admin/login
        admin/documents/        # POST/GET proxy → /api/upload
        tests/run/              # GET proxy → /api/tests/run (SSE)
        tests/run-unit/         # GET proxy → /api/tests/run-unit (SSE)
        tests/run-review/       # GET proxy → /api/tests/run-review (SSE)
    lib/
      i18n.ts                   # All UI string translations
      api.ts                    # Client-side API helpers
  .env.example                  # API_URL=http://localhost:8000
  vercel.json                   # Vercel build config
```

---

## Deploying to Vercel

1. Push the repo to GitHub
2. Import in [vercel.com](https://vercel.com) → set **Root Directory** to `frontend`
3. Add environment variable: `API_URL=https://your-fastapi-host`
4. Deploy — Vercel handles the SvelteKit build automatically

---

## Environment Variables

| Variable | Default | Where |
|---|---|---|
| `ANTHROPIC_API_KEY` | — (required) | Backend |
| `ADMIN_PASSWORD` | `admin` | Backend |
| `API_URL` | `http://localhost:8000` | Frontend `.env` |

**Never commit** `ANTHROPIC_API_KEY` or `ADMIN_PASSWORD`. Both are read from environment only. `.env` is gitignored; only `.env.example` is committed.

---

## Design System

EU-inspired palette used throughout:

- **Primary blue** `#003F8A`
- **Interactive blue** `#0056B3`
- **Accent gold** `#FFB800`
- **Background** `#FAFBFD`
- **Fonts** Inter (body) · Plus Jakarta Sans (headings)
