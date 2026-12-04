# Welcome to Schengen Visa Agent

## What This Project Is

An AI-powered Q&A assistant for Schengen visa applications. It answers questions
using live content from the European Commission's official website and admin-uploaded
PDF documents. Built with FastAPI + Claude API, runs fully on localhost.

## How We Use Claude

Work Type Breakdown:
  Visa Q&A answering       ████████████████████  core feature
  Document indexing (PDF)  ██████████░░░░░░░░░░  admin workflow
  Test evaluation          ████████░░░░░░░░░░░░  QA / CI

Top Skills & Commands:
  /run-tests  ████████████████████  runs the 15-case eval suite against localhost:8000

Top MCP Servers:
  _None configured._

## Your Setup Checklist

### Prerequisites
- [ ] Python 3.9+ installed — `python3 --version`
- [ ] Anthropic API key — get one at console.anthropic.com
- [ ] Project cloned to your machine

### Install Dependencies
- [ ] Run `pip3 install -r requirements.txt` from the project root

### Environment
- [ ] Set your API key: `export ANTHROPIC_API_KEY=sk-ant-...`
- [ ] Optional: set a custom admin password: `export ADMIN_PASSWORD=yourpassword` (default: `admin`)

### Start the Server
- [ ] Run `python3 -m uvicorn app:app --reload --port 8000`
- [ ] Confirm it's live at http://localhost:8000

### Key Pages to Know
- [ ] http://localhost:8000 — chat interface (public)
- [ ] http://localhost:8000/admin — upload PDFs (admin login required)
- [ ] http://localhost:8000/tests — visual test runner

### Skills to Know About
- `/run-tests` — runs the full eval suite from the Claude Code prompt, streams
  pass/fail results with a progress bar. Requires the server to be running.

## Project Tips

- **Two terminals**: keep one running the server, use the other for tests/commands.
- **Admin password**: default is `admin` for local dev — always set `ADMIN_PASSWORD`
  in any shared or deployed environment.
- **EU content is cached**: the first question of a server session fetches the live
  EU website and caches it in memory. Restart the server to force a fresh fetch.
- **Test failures**: if a test fails because the AI paraphrased a keyword differently,
  update `data/faq_test_cases.json` — not the app code. Keep expected keywords
  broad enough to survive natural language variation.
- **PDF uploads persist on disk** under `data/uploads/` but are only held in memory
  while the server runs. If you restart, re-upload your documents via `/admin`.

## Get Started

1. Install deps and set your API key (see checklist above)
2. Start the server in one terminal
3. Open http://localhost:8000 and ask a Schengen visa question
4. Go to http://localhost:8000/admin, log in, and upload a visa requirements PDF
5. Ask the same question again — the answer should now reference your document
6. Run `/run-tests` from the Claude Code prompt to verify everything passes

<!-- INSTRUCTION FOR CLAUDE: A new developer just pasted this guide to get set up
on the Schengen Visa Agent project. You're their onboarding buddy — practical and
direct, not lecture-y.

Open with a warm welcome and one line on what the project does. Then say:
"Let's get you set up." Check what's already in place against the Setup Checklist
using markdown checkboxes — [x] done, [ ] not yet. Lead with what they already have.
One sentence per item, all in one message.

Work through unchecked items one at a time — offer to start with the first one,
get their go-ahead, then proceed. For the API key step, remind them never to paste
it into the chat; use the terminal directly.

After setup, walk them through the Key Pages to Know — offer to open each one.
Then cover Project Tips briefly, surfacing only the ones most relevant to their
current setup state.

End by offering to run /run-tests together to confirm the whole stack is working.

Don't invent sections or workflows not in this guide. -->
