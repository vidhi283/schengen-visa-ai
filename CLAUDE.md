# Schengen Visa AI Agent — Project Rules

## What This Project Is

A locally-hosted AI Q&A assistant for Schengen visa applications. Answers are sourced
from the European Commission's official website and admin-uploaded PDFs. Built with
FastAPI + Claude API.

## Stack

- **Backend:** Python 3.9+, FastAPI, Uvicorn
- **AI:** Anthropic Claude API — model `claude-sonnet-4-6`, max_tokens 1024
- **PDF extraction:** pdfplumber
- **EU content:** httpx + BeautifulSoup4, cached in memory per server session
- **Frontend:** Vanilla HTML/CSS/JS (no framework)
- **Tests:** pytest + custom evaluator; visual runner via SSE at `/tests`

## Running the App

**FastAPI backend (required for both setups):**
```bash
export ANTHROPIC_API_KEY=sk-ant-...
python3 -m uvicorn app:app --reload --port 8000
```

**SvelteKit frontend (Vercel-deployable):**
```bash
cd frontend
cp .env.example .env   # already set to http://localhost:8000
npm install
npm run dev            # http://localhost:5173
```

- Chat (SvelteKit): http://localhost:5173
- Admin (SvelteKit): http://localhost:5173/admin
- Chat (FastAPI legacy): http://localhost:8000
- Admin (FastAPI legacy): http://localhost:8000/admin (default password: `admin`)
- Tests: http://localhost:8000/tests

## Key Routes

| Route | Description |
|-------|-------------|
| `POST /api/ask` | AI answer — requires `ANTHROPIC_API_KEY` |
| `POST /api/upload` | PDF upload — requires `X-Admin-Token` header |
| `GET /api/documents` | List indexed documents (public) |
| `DELETE /api/documents/{filename}` | Remove document (admin only) |
| `GET /api/tests/cases` | Test case definitions as JSON |
| `GET /api/tests/run` | Stream test execution as SSE |
| `POST /api/admin/login` | Returns session token |

## File Structure

```
app.py                    — FastAPI backend (all routes + AI logic)
evaluator.py              — Keyword/forbidden-content evaluation helpers
static/chat.html          — Chat UI (FastAPI legacy)
static/admin.html         — Admin panel (FastAPI legacy)
static/tests.html         — Visual test runner
static/app.js             — Chat page JavaScript
static/style.css          — Shared design system (EU blue #003F8A, gold #FFB800)
data/faq_test_cases.json  — 15 Q&A test cases
data/uploads/             — Uploaded PDFs (persisted on disk)
src/agent.py              — get_response() wrapper for pytest (supports TEST_TARGET env)
tests/test_agent.py       — pytest parametrized test suite
feature-specs/            — PRD documents
onboarding.md             — Developer onboarding guide

frontend/                 — SvelteKit app (deploys to Vercel)
  src/routes/
    +page.svelte          — Applicant chat UI
    admin/+page.svelte    — Admin console
    api/chat/             — POST proxy → FastAPI /api/ask
    api/documents/        — GET proxy → FastAPI /api/documents
    api/admin/login/      — POST proxy → FastAPI /api/admin/login
    api/admin/documents/  — POST/GET proxy → FastAPI /api/upload
    api/admin/documents/[filename]/ — DELETE proxy
  src/lib/api.ts          — Client-side API helpers
  .env                    — API_URL=http://localhost:8000 (local dev)
  vercel.json             — Vercel build config
```

## Running Tests

```bash
# Against SvelteKit frontend (default — both servers must be running)
python3 -m pytest tests/ -v -s

# Against FastAPI backend directly
TEST_TARGET=fastapi python3 -m pytest tests/ -v -s

# Visual browser runner
open http://localhost:8000/tests

# Claude Code slash command
/run-tests
```

## Design System

- Primary blue: `#003F8A` (EU blue)
- Interactive blue: `#0056B3`
- Accent gold: `#FFB800` (EU stars)
- Background: `#FAFBFD`
- Fonts: Inter (body), Plus Jakarta Sans (headings)

## Coding Rules

- Keep the model ID as `claude-sonnet-4-6` — do not downgrade
- Admin auth uses `X-Admin-Token` header; tokens live in `_admin_tokens` (in-memory set)
- EU website content is cached in `_eu_cache` — restart server to force a fresh fetch
- PDFs persist to `data/uploads/` on disk but are only held in `uploaded_docs` dict while
  the server is running; re-upload after restart
- All user-supplied values must be escaped with `esc()` before HTML insertion (XSS)
- Test keywords should be broad enough to survive natural language variation — update
  `data/faq_test_cases.json` when the AI paraphrases, not the app code
- Never hard-code `ANTHROPIC_API_KEY` or `ADMIN_PASSWORD` — read from environment only

## Environment Variables

| Variable | Default | Notes |
|----------|---------|-------|
| `ANTHROPIC_API_KEY` | (required) | Anthropic API key |
| `ADMIN_PASSWORD` | `admin` | Change for any shared/deployed environment |

## Features Built

- AI Q&A chat with markdown rendering and thumbs up/down feedback
- 7 topic chips + 3 suggestion chips in the chat sidebar
- Admin login with session tokens; PDF upload/delete
- Knowledge base shown read-only in chat sidebar
- Visual test runner with live SSE step-by-step activity log
- Floating Action Button (FAB) on chat + admin pages → links to /tests
- `/run-tests` Claude Code slash command (mod in `~/.claude/dev-mods/`)
- pytest suite with 15 test cases in `data/faq_test_cases.json`
- `onboarding.md` for new developers
- PRD saved to `feature-specs/` and `Downloads/Visa Agent PRD.docx`
