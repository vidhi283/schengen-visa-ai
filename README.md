# Schengen Visa AI Assistant

An AI-powered Q&A assistant for Schengen visa applications. Answers are sourced from the European Commission's official website and admin-uploaded PDFs, powered by Claude AI.

![EU Design](https://img.shields.io/badge/design-EU%20blue%20%23003F8A-003F8A?style=flat-square) ![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688?style=flat-square&logo=fastapi) ![SvelteKit](https://img.shields.io/badge/frontend-SvelteKit-FF3E00?style=flat-square&logo=svelte) ![Claude](https://img.shields.io/badge/AI-Claude%20Sonnet-6B2FBF?style=flat-square)

---

## Features

- **AI Q&A** — Ask anything about Schengen visas; answers drawn from official EU sources and uploaded PDFs
- **Multilingual** — Full UI + AI responses in English, Español, Français, and हिन्दी
- **Admin panel** — Upload/delete PDF documents to extend the knowledge base
- **Test runner** — 15 Q&A test cases with live SSE streaming, language tabs, stats, and stop support
- **Vercel-ready** — SvelteKit frontend deploys to Vercel with one click; FastAPI backend runs anywhere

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

---

## Getting Started

### 1. Backend

```bash
# Install dependencies
pip install -r requirements.txt

# Set required env vars
export ANTHROPIC_API_KEY=sk-ant-...
export ADMIN_PASSWORD=your-password   # default: admin

# Start the server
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
| `http://localhost:5173` | Chat UI (SvelteKit) |
| `http://localhost:5173/tests` | Visual test runner |
| `http://localhost:8000/admin` | Admin panel (FastAPI legacy) |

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

Navigate to `/tests` to run the 15 built-in Q&A test cases.

- **Language tabs** — Run the same cases in any of the 4 languages
- **Live SSE** — Results stream in one by one as Claude answers
- **Stop button** — Cancel mid-run; resets in-flight cards immediately
- **Stats bar** — Passed / Failed / Run / Time
- **Keyword checks** — English only; non-English runs check for unsafe content and non-empty responses

```bash
# Run via pytest (against SvelteKit by default)
python3 -m pytest tests/ -v -s

# Run against FastAPI directly
TEST_TARGET=fastapi python3 -m pytest tests/ -v -s
```

---

## Project Structure

```
app.py                    # FastAPI backend — all routes + AI logic
evaluator.py              # Keyword/forbidden-content evaluation helpers
static/                   # Legacy FastAPI HTML pages
data/
  faq_test_cases.json     # 15 test cases with translations (EN/ES/FR/HI)
  uploads/                # Uploaded PDFs (gitignored)
src/agent.py              # get_response() wrapper for pytest
tests/test_agent.py       # pytest parametrized suite

frontend/                 # SvelteKit app
  src/
    routes/
      +page.svelte        # Chat UI
      tests/+page.svelte  # Test runner
      api/                # Proxy routes → FastAPI
    lib/
      i18n.ts             # All UI string translations
      api.ts              # Client-side API helpers
  vercel.json             # Vercel config
```

---

## Deploying to Vercel

1. Push the repo to GitHub (done ✓)
2. Import the repo in [vercel.com](https://vercel.com) → set **Root Directory** to `frontend`
3. Add environment variable: `API_URL=https://your-fastapi-host`
4. Deploy — Vercel handles the SvelteKit build automatically

---

## Environment Variables

| Variable | Default | Required |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | ✅ Backend |
| `ADMIN_PASSWORD` | `admin` | Backend |
| `API_URL` | `http://localhost:8000` | Frontend |

---

## Design System

EU-inspired palette used throughout:

- **Primary blue** `#003F8A`
- **Interactive blue** `#0056B3`
- **Accent gold** `#FFB800`
- **Background** `#FAFBFD`
- **Fonts** Inter (body) · Plus Jakarta Sans (headings)
