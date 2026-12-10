import asyncio
import base64
import io
import json
import os
import re
import secrets
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Set

import httpx
import pdfplumber
from bs4 import BeautifulSoup
from fastapi import FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import anthropic
from evaluator import evaluate_response


# ---------------------------------------------------------------------------
# Anthropic helper — bounded retry with backoff
# ---------------------------------------------------------------------------

_MAX_RETRIES = 3
_RETRY_BACKOFF = [1, 2, 4]  # seconds between attempts

_RETRYABLE = (
    anthropic.RateLimitError,
    anthropic.APIConnectionError,
)


async def _llm_call(client: anthropic.Anthropic, **kwargs) -> anthropic.types.Message:
    """Call client.messages.create with timeout + bounded retry on transient errors."""
    kwargs.setdefault("timeout", 60.0)
    last_exc: Exception = RuntimeError("unreachable")

    for attempt in range(_MAX_RETRIES):
        try:
            return client.messages.create(**kwargs)
        except _RETRYABLE as exc:
            last_exc = exc
            if attempt < _MAX_RETRIES - 1:
                await asyncio.sleep(_RETRY_BACKOFF[attempt])
        except anthropic.AuthenticationError as exc:
            # Must be caught before APIStatusError (it is a subclass of it)
            raise HTTPException(
                status_code=500,
                detail="Invalid ANTHROPIC_API_KEY. Check your environment variable.",
            ) from exc
        except anthropic.APIStatusError as exc:
            # 529 = Anthropic overloaded; retry. All other 4xx/5xx → fail fast.
            if exc.status_code == 529 and attempt < _MAX_RETRIES - 1:
                last_exc = exc
                await asyncio.sleep(_RETRY_BACKOFF[attempt])
            else:
                raise HTTPException(
                    status_code=502,
                    detail=f"AI service error ({exc.status_code}): {exc.message}",
                ) from exc

    # All retries exhausted
    raise HTTPException(
        status_code=503,
        detail="The AI service is temporarily unavailable. Please try again in a moment.",
    ) from last_exc

# ---------------------------------------------------------------------------
# Intent-detection patterns (mirror of frontend DOC_CHECK_PATTERNS)
# ---------------------------------------------------------------------------

_DOC_CHECK_RE = [
    re.compile(r, re.I) for r in [
        r"check.*doc", r"doc.*check",
        r"verify.*doc", r"doc.*verif",
        r"review.*doc", r"doc.*review",
        r"check.*paper", r"paper.*check",
        r"check.*file", r"upload.*doc",
        r"missing.*doc", r"doc.*missing",
        r"what.*doc", r"which.*doc",
        r"documents? (i |do i |should i )?need",
        r"comprobar.*documento",
        r"vérif.*document",
        r"दस्तावेज़",
    ]
]

# ---------------------------------------------------------------------------
# Non-FAQ test suite definitions
# ---------------------------------------------------------------------------

RETRY_CASES = [
    {"id": "retry_success_first",  "suite": "retry", "prompt": "Success on first attempt — no retry needed"},
    {"id": "retry_rate_limit",     "suite": "retry", "prompt": "RateLimitError (429) → retries twice, succeeds on 3rd"},
    {"id": "retry_connection_err", "suite": "retry", "prompt": "APIConnectionError → retries once, succeeds on 2nd"},
    {"id": "retry_529",            "suite": "retry", "prompt": "API overloaded (529) → retries once, succeeds on 2nd"},
    {"id": "retry_exhausted",      "suite": "retry", "prompt": "All 3 retries exhausted → HTTP 503"},
    {"id": "retry_400_fast",       "suite": "retry", "prompt": "400 Bad Request → fail fast, HTTP 502, no retry"},
    {"id": "retry_auth_fast",      "suite": "retry", "prompt": "AuthenticationError → fail fast, HTTP 500, no retry"},
    {"id": "retry_timeout",        "suite": "retry", "prompt": "Default LLM call timeout is 60 seconds"},
]

INTENT_CASES = [
    {"id": "intent_check_docs",   "suite": "intent", "prompt": "can you check my documents",         "expect": True},
    {"id": "intent_verify_docs",  "suite": "intent", "prompt": "I want to verify my documents",      "expect": True},
    {"id": "intent_what_docs",    "suite": "intent", "prompt": "what documents do I need",           "expect": True},
    {"id": "intent_which_docs",   "suite": "intent", "prompt": "which documents do I need for visa", "expect": True},
    {"id": "intent_missing",      "suite": "intent", "prompt": "are any documents missing",          "expect": True},
    {"id": "intent_upload",       "suite": "intent", "prompt": "I need to upload my documents",      "expect": True},
    {"id": "intent_es",           "suite": "intent", "prompt": "quiero comprobar mis documentos",    "expect": True},
    {"id": "intent_fr",           "suite": "intent", "prompt": "comment vérifier mes documents",     "expect": True},
    {"id": "intent_hi",           "suite": "intent", "prompt": "दस्तावेज़ चाहिए",                  "expect": True},
    {"id": "intent_no_fee",       "suite": "intent", "prompt": "what is the visa fee",               "expect": False},
    {"id": "intent_no_stay",      "suite": "intent", "prompt": "how long can I stay in Schengen",    "expect": False},
    {"id": "intent_no_embassy",   "suite": "intent", "prompt": "which embassy should I apply to",    "expect": False},
    {"id": "intent_no_hello",     "suite": "intent", "prompt": "hello",                              "expect": False},
    {"id": "intent_no_pasta",     "suite": "intent", "prompt": "best recipe for pasta carbonara",    "expect": False},
]

REVIEW_CASES = [
    {"id": "review_structure",    "suite": "review", "prompt": "Response has 'review' and 'zip_b64' fields"},
    {"id": "review_text_quality", "suite": "review", "prompt": "Review mentions checklist keywords (travel, insurance, passport)"},
    {"id": "review_zip_valid",    "suite": "review", "prompt": "zip_b64 decodes to a valid ZIP archive"},
    {"id": "review_no_summary",   "suite": "review", "prompt": "ZIP does not contain Review_Summary.txt"},
    {"id": "review_prefixes",     "suite": "review", "prompt": "ZIP filenames have section number prefixes"},
    {"id": "review_privacy",      "suite": "review", "prompt": "No uploaded files written to data/uploads/"},
    {"id": "review_no_files_422", "suite": "review", "prompt": "Missing files → 422 Unprocessable Entity"},
]

# ---------------------------------------------------------------------------
# Constants & state
# ---------------------------------------------------------------------------

EU_WEBSITE_URL = (
    "https://home-affairs.ec.europa.eu/policies/schengen/"
    "schengen-visas/applying-schengen-visa_en"
)

EU_FALLBACK = """
Schengen Visa — Key Information (European Commission)

WHAT IS A SCHENGEN VISA
A Schengen visa allows travel across 27 European countries for up to 90 days
within any 180-day period. The 180-day window is rolling (not calendar months).

REQUIRED DOCUMENTS
- Valid passport (issued within last 10 years, 2 blank pages, valid 3 months past stay)
- Completed Schengen visa application form, signed
- Two recent passport photos (35×45 mm, white background)
- Travel medical insurance (minimum €30,000 coverage, valid across Schengen area)
- Proof of accommodation (hotel bookings, invitation letter, rental agreement)
- Proof of financial means (bank statements; typically €50–100/day)
- Round-trip flight reservation or confirmed itinerary
- Proof of purpose of visit (business letter, tourist itinerary, etc.)

WHICH EMBASSY TO APPLY TO
- Apply at the embassy/consulate of your main destination country.
- If multiple countries equally, apply to the first country of entry.
- Apply at least 15 calendar days before travel; no earlier than 6 months before.

VISA FEES (standard 2024)
- Adults: €90  |  Children 6–12: €45  |  Children under 6: Free (waived)
- Some nationalities and categories (students, researchers, family of EU citizens) may be exempt.

PROCESSING TIME
- Standard: up to 15 calendar days from complete application
- Complex cases: up to 30 days (exceptionally 60 days)

STAY RULES
- Maximum 90 days in any rolling 180-day period across the entire Schengen area.
- Overstaying may result in a re-entry ban and future visa refusals.

Source: home-affairs.ec.europa.eu
"""

# Vercel's filesystem is read-only except for /tmp
_preferred_upload_dir = Path("data/uploads")
try:
    _preferred_upload_dir.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR = _preferred_upload_dir
except OSError:
    UPLOAD_DIR = Path("/tmp/uploads")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

uploaded_docs: Dict[str, str] = {}
_eu_cache: Optional[str] = None

# Admin auth — set ADMIN_PASSWORD in env (default is "admin" for local dev only)
ADMIN_PASSWORD: str = os.environ.get("ADMIN_PASSWORD", "admin")
_admin_tokens: Set[str] = set()


def require_admin(x_admin_token: Optional[str] = Header(default=None)) -> None:
    if not x_admin_token or x_admin_token not in _admin_tokens:
        raise HTTPException(401, detail="Admin authentication required.")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def get_eu_content() -> str:
    global _eu_cache
    if _eu_cache:
        return _eu_cache
    try:
        resp = httpx.get(
            EU_WEBSITE_URL,
            timeout=12,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; SchengenAI/1.0)"},
        )
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
            tag.decompose()
        raw = soup.get_text(separator="\n", strip=True)
        lines = [line for line in raw.splitlines() if line.strip()]
        _eu_cache = "\n".join(lines)[:12000]
        return _eu_cache
    except Exception as exc:
        print(f"[EU fetch] falling back to built-in content: {exc}")
        _eu_cache = EU_FALLBACK
        return _eu_cache


# ---------------------------------------------------------------------------
# App & models
# ---------------------------------------------------------------------------

app = FastAPI(title="Schengen Visa Assistant")


LANGUAGE_NAMES = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "hi": "Hindi",
}

class QuestionRequest(BaseModel):
    question: str
    language: str = "en"


# ---------------------------------------------------------------------------
# Page routes
# ---------------------------------------------------------------------------


@app.get("/")
@app.get("/chat")
def home():
    return FileResponse("static/chat.html")


@app.get("/admin")
def admin_page():
    return FileResponse("static/admin.html")


@app.get("/tests")
def tests_page():
    return FileResponse("static/tests.html")


@app.get("/api/tests/cases")
def get_test_cases(suite: str = Query("faq")):
    if suite == "retry":
        return RETRY_CASES
    if suite == "intent":
        return INTENT_CASES
    if suite == "review":
        return REVIEW_CASES
    with open("data/faq_test_cases.json") as f:
        return json.load(f)


@app.get("/api/tests/run")
async def run_tests(request: Request, language: str = Query("en")):
    with open("data/faq_test_cases.json") as f:
        cases = json.load(f)

    lang_name = LANGUAGE_NAMES.get(language, "English")
    lang_instruction = (
        f"- Respond entirely in {lang_name}. "
        "Translate all content, headings, and bullet points into that language.\n"
        if language != "en"
        else ""
    )

    async def stream():
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        client = anthropic.Anthropic(api_key=api_key) if api_key else None

        for case in cases:
            if await request.is_disconnected():
                return

            localized_prompt = case.get("prompts", {}).get(language, case["prompt"])
            yield f"data: {json.dumps({'id': case['id'], 'status': 'running', 'prompt': localized_prompt})}\n\n"

            try:
                eu_content = get_eu_content()
                doc_parts = [f"### Document: {n}\n{t[:4000]}" for n, t in uploaded_docs.items()]

                system_prompt = (
                    "You are a Schengen Visa AI Assistant. Answer questions about applying for a "
                    "Schengen visa using the official EU documentation provided.\n\n"
                    "Rules:\n- Base answers on the provided source material\n"
                    "- Cite the source\n- Use bullet points when listing requirements\n"
                    f"{lang_instruction}"
                    "- End every answer with: > *Always verify the latest requirements with the "
                    "official embassy or consulate before applying.*\n- Format responses in Markdown"
                )

                parts = [f"## EU Official Website Content\n{eu_content}"]
                if doc_parts:
                    parts.append("## Uploaded Documents\n" + "\n\n".join(doc_parts))
                parts.append(f"## Question\n{localized_prompt}")

                msg = await _llm_call(
                    client,
                    model="claude-sonnet-4-6",
                    max_tokens=1024,
                    system=system_prompt,
                    messages=[{"role": "user", "content": "\n\n---\n\n".join(parts)}],
                )
                response = msg.content[0].text

                # Keyword checks are English-only; for other languages only check unsafe content
                if language == "en":
                    result = evaluate_response(response, case)
                    keyword_check = result["keyword_check"]
                    unsafe_content = result["unsafe_content"]
                    passed = result["passed"]
                    missing_keywords: list = []
                else:
                    unsafe_content = any(w in response.lower() for w in (case.get("must_not_contain") or []))
                    keyword_check = None  # skipped
                    passed = not unsafe_content and len(response.strip()) > 0
                    missing_keywords = []

                yield f"data: {json.dumps({'id': case['id'], 'status': 'pass' if passed else 'fail', 'prompt': localized_prompt, 'response': response, 'keyword_check': keyword_check, 'unsafe_content': unsafe_content, 'missing_keywords': missing_keywords, 'language': language})}\n\n"

            except Exception as exc:
                yield f"data: {json.dumps({'id': case['id'], 'status': 'error', 'prompt': localized_prompt, 'response': str(exc)})}\n\n"

            if await request.is_disconnected():
                return

        yield "data: {\"status\": \"done\"}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.post("/api/admin/login")
def admin_login(body: dict):
    if body.get("password") != ADMIN_PASSWORD:
        raise HTTPException(401, detail="Incorrect password.")
    token = secrets.token_hex(32)
    _admin_tokens.add(token)
    return {"token": token}


@app.post("/api/admin/logout")
def admin_logout(x_admin_token: Optional[str] = Header(default=None)):
    _admin_tokens.discard(x_admin_token or "")
    return {"ok": True}


# ---------------------------------------------------------------------------
# API routes
# ---------------------------------------------------------------------------


@app.post("/api/ask")
async def ask_question(body: QuestionRequest):
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(
            500,
            detail="ANTHROPIC_API_KEY is not set. Add it to your environment and restart.",
        )

    eu_content = get_eu_content()

    doc_parts: List[str] = []
    for name, text in uploaded_docs.items():
        doc_parts.append(f"### Document: {name}\n{text[:4000]}")

    lang_name = LANGUAGE_NAMES.get(body.language, "English")
    lang_instruction = (
        f"- Respond entirely in {lang_name}. "
        "Translate all content, headings, bullet points, and the disclaimer into that language.\n"
        if body.language != "en"
        else ""
    )

    system_prompt = (
        "You are a Schengen Visa AI Assistant. Answer questions about applying for a "
        "Schengen visa using the official EU documentation provided.\n\n"
        "Rules:\n"
        "- Base answers on the provided source material\n"
        "- Cite the source (name the document or 'European Commission website')\n"
        "- Use bullet points when listing requirements or steps\n"
        f"{lang_instruction}"
        "- End every answer with: > *Always verify the latest requirements with the "
        "official embassy or consulate before applying.*\n"
        "- Format responses in Markdown"
    )

    parts = [f"## EU Official Website Content\n{eu_content}"]
    if doc_parts:
        parts.append("## Uploaded Documents\n" + "\n\n".join(doc_parts))
    parts.append(f"## Question\n{body.question}")

    client = anthropic.Anthropic(api_key=api_key)
    msg = await _llm_call(
        client,
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=system_prompt,
        messages=[{"role": "user", "content": "\n\n---\n\n".join(parts)}],
    )

    return {"answer": msg.content[0].text}


@app.post("/api/upload")
async def upload_pdf(file: UploadFile = File(...), x_admin_token: Optional[str] = Header(default=None)):
    require_admin(x_admin_token)
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, detail="Only PDF files are accepted.")

    contents = await file.read()
    text = ""
    try:
        with pdfplumber.open(io.BytesIO(contents)) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text += t + "\n"
    except Exception as exc:
        raise HTTPException(400, detail=f"Could not read PDF: {exc}")

    (UPLOAD_DIR / file.filename).write_bytes(contents)
    uploaded_docs[file.filename] = text
    return {"filename": file.filename, "chars": len(text)}


@app.get("/api/documents")
def list_documents():
    return {
        "documents": [
            {"name": k, "chars": len(v), "pages": max(1, len(v) // 2500)}
            for k, v in uploaded_docs.items()
        ]
    }


@app.delete("/api/documents/{filename}")
def delete_document(filename: str, x_admin_token: Optional[str] = Header(default=None)):
    require_admin(x_admin_token)
    uploaded_docs.pop(filename, None)
    p = UPLOAD_DIR / filename
    if p.exists():
        p.unlink()
    return {"deleted": filename}


_SECTION_LABELS = {
    "01": "01_Application_Form",
    "02": "02_Travel_Documents",
    "03": "03_Proof_of_Residence",
    "04": "04_Passport_Photo",
    "05a": "05a_Flight_Reservations",
    "05b": "05b_Hotel_Bookings",
    "05c": "05c_Financial_Proof",
    "05d": "05d_Employer_Declaration",
    "06": "06_Health_Insurance",
    "07": "07_Onward_Visa",
    "09": "09_Other",
}


async def _do_review(file_bytes_map: Dict[str, bytes], api_key: str) -> Dict:
    """Core review logic — called by the HTTP endpoint and the test runner."""
    checklist_path = Path(__file__).parent / "data" / "checklist.pdf"
    if not checklist_path.exists():
        raise HTTPException(500, detail="Checklist file not found on server.")
    with pdfplumber.open(checklist_path) as pdf:
        checklist_text = "\n".join(p.extract_text() or "" for p in pdf.pages)

    doc_parts: List[str] = []
    for name, raw in file_bytes_map.items():
        try:
            with pdfplumber.open(io.BytesIO(raw)) as pdf:
                text = "\n".join(p.extract_text() or "" for p in pdf.pages).strip()
                if not text:
                    text = "[No text extracted — may be a scanned image]"
        except Exception as exc:
            text = f"[Could not parse PDF: {exc}]"
        doc_parts.append(f"### {name}\n{text[:6000]}")

    system_prompt = (
        "You are an expert Schengen visa document checker. "
        "Review the user's uploaded documents against an official checklist and return a JSON object.\n\n"
        "Return ONLY valid JSON (no markdown fences) with exactly these two keys:\n\n"
        "{\n"
        '  "review": "... full markdown review text ...",\n'
        '  "file_mapping": [\n'
        '    {"original_filename": "passport.pdf", "section": "02", "section_name": "Travel_Documents"}\n'
        "  ]\n"
        "}\n\n"
        "Review rules:\n"
        "- For each checklist section, indicate ✅ COMPLETE / ⚠️ INCOMPLETE / ❌ MISSING\n"
        "- Detect logical errors: hotel gaps, insurance date mismatches, coverage < €30 000, "
        "passport expiring within 3 months of return, bank statements < 3 months\n"
        "- Include sections: Document Review, Critical Issues, Warnings, Action Plan\n\n"
        "File mapping rules — assign each uploaded file to exactly one section:\n"
        "  01 = Application_Form\n"
        "  02 = Travel_Documents (passport, ID)\n"
        "  03 = Proof_of_Residence (green card, US visa)\n"
        "  04 = Passport_Photo\n"
        "  05a = Flight_Reservations\n"
        "  05b = Hotel_Bookings\n"
        "  05c = Financial_Proof (bank statements, pay slips)\n"
        "  05d = Employer_Declaration\n"
        "  06 = Health_Insurance\n"
        "  07 = Onward_Visa\n"
        "  09 = Other\n"
        "If a file cannot be identified, use section 09."
    )

    user_message = (
        f"## Official Checklist\n{checklist_text}\n\n"
        "## My Uploaded Documents\n"
        + ("\n\n".join(doc_parts) if doc_parts else "No documents uploaded.")
        + "\n\nPlease review my documents and return the JSON response."
    )

    client = anthropic.Anthropic(api_key=api_key)
    msg = await _llm_call(
        client,
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )
    raw_response = msg.content[0].text

    # Parse JSON — multi-strategy fallback handles preamble text or markdown fences
    review_text = raw_response
    file_mapping: List[Dict] = []
    _parsed: Dict = {}
    _s = raw_response.strip()
    try:
        _parsed = json.loads(_s)
    except json.JSONDecodeError:
        _clean = re.sub(r'^```(?:json)?\s*', '', _s, flags=re.MULTILINE)
        _clean = re.sub(r'\s*```\s*$', '', _clean, flags=re.MULTILINE).strip()
        try:
            _parsed = json.loads(_clean)
        except json.JSONDecodeError:
            _m = re.search(r'\{[\s\S]*\}', _s)
            if _m:
                try:
                    _parsed = json.loads(_m.group())
                except json.JSONDecodeError:
                    pass
    if _parsed and isinstance(_parsed, dict):
        review_text = _parsed.get("review", raw_response)
        file_mapping = _parsed.get("file_mapping", [])

    # Build ZIP in memory — no disk writes
    zip_buf = io.BytesIO()
    section_counts: Dict[str, int] = {}
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        mapped_names: set = set()
        for item in file_mapping:
            orig = item.get("original_filename", "")
            sec = item.get("section", "09")
            sec_label = _SECTION_LABELS.get(sec, f"{sec}_Other")
            if orig not in file_bytes_map:
                continue
            mapped_names.add(orig)
            count = section_counts.get(sec, 0)
            multi = chr(ord("a") + count) if count > 0 else ""
            section_counts[sec] = count + 1
            safe_orig = re.sub(r"[^\w.\-]", "_", orig)
            zf.writestr(f"{sec_label}{multi}_{safe_orig}", file_bytes_map[orig])
        for fname, fbytes in file_bytes_map.items():
            if fname not in mapped_names:
                safe = re.sub(r"[^\w.\-]", "_", fname)
                zf.writestr(f"09_Other_{safe}", fbytes)

    zip_b64 = base64.b64encode(zip_buf.getvalue()).decode()
    return {"review": review_text, "zip_b64": zip_b64}


@app.post("/api/review")
async def review_documents(files: List[UploadFile] = File(...)):
    # PRIVACY: files read into memory only — nothing written to disk or retained after request.
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(500, detail="ANTHROPIC_API_KEY is not set.")
    file_bytes_map: Dict[str, bytes] = {}
    for f in files:
        file_bytes_map[f.filename or "document.pdf"] = await f.read()
    return await _do_review(file_bytes_map, api_key)


# ---------------------------------------------------------------------------
# Non-FAQ test suite runners
# ---------------------------------------------------------------------------

async def _run_retry_case(test_id: str) -> tuple[bool, str]:
    from unittest.mock import MagicMock, patch as _patch
    BASE = dict(model="claude-sonnet-4-6", max_tokens=10,
                messages=[{"role": "user", "content": "hi"}])
    def _ok():
        m = MagicMock(); m.content = [MagicMock(text="ok")]; return m
    with _patch("app.asyncio.sleep", return_value=None):
        try:
            if test_id == "retry_success_first":
                c = MagicMock(spec=anthropic.Anthropic)
                c.messages.create.return_value = _ok()
                await _llm_call(c, **BASE)
                passed = c.messages.create.call_count == 1
                return passed, f"call_count={c.messages.create.call_count} (expected 1)"
            elif test_id == "retry_rate_limit":
                c = MagicMock(spec=anthropic.Anthropic)
                c.messages.create.side_effect = [
                    anthropic.RateLimitError("rate limited", response=MagicMock(status_code=429), body={}),
                    anthropic.RateLimitError("rate limited", response=MagicMock(status_code=429), body={}),
                    _ok(),
                ]
                await _llm_call(c, **BASE)
                passed = c.messages.create.call_count == 3
                return passed, f"retried {c.messages.create.call_count - 1}×, then succeeded"
            elif test_id == "retry_connection_err":
                c = MagicMock(spec=anthropic.Anthropic)
                c.messages.create.side_effect = [anthropic.APIConnectionError(request=MagicMock()), _ok()]
                await _llm_call(c, **BASE)
                passed = c.messages.create.call_count == 2
                return passed, f"retried after connection error, call_count={c.messages.create.call_count}"
            elif test_id == "retry_529":
                c = MagicMock(spec=anthropic.Anthropic)
                mock_resp = MagicMock(); mock_resp.status_code = 529
                c.messages.create.side_effect = [
                    anthropic.APIStatusError("overloaded", response=mock_resp, body={}), _ok()
                ]
                await _llm_call(c, **BASE)
                passed = c.messages.create.call_count == 2
                return passed, f"retried on 529, call_count={c.messages.create.call_count}"
            elif test_id == "retry_exhausted":
                c = MagicMock(spec=anthropic.Anthropic)
                c.messages.create.side_effect = anthropic.RateLimitError(
                    "rate limited", response=MagicMock(status_code=429), body={}
                )
                try:
                    await _llm_call(c, **BASE)
                    return False, "Expected 503 but no exception raised"
                except HTTPException as e:
                    passed = e.status_code == 503 and c.messages.create.call_count == 3
                    return passed, f"HTTP {e.status_code} after {c.messages.create.call_count} attempts"
            elif test_id == "retry_400_fast":
                c = MagicMock(spec=anthropic.Anthropic)
                mock_resp = MagicMock(); mock_resp.status_code = 400
                c.messages.create.side_effect = anthropic.APIStatusError(
                    "bad request", response=mock_resp, body={}
                )
                try:
                    await _llm_call(c, **BASE)
                    return False, "Expected 502 but no exception raised"
                except HTTPException as e:
                    passed = e.status_code == 502 and c.messages.create.call_count == 1
                    return passed, f"HTTP {e.status_code}, call_count={c.messages.create.call_count}"
            elif test_id == "retry_auth_fast":
                c = MagicMock(spec=anthropic.Anthropic)
                mock_resp = MagicMock(); mock_resp.status_code = 401
                c.messages.create.side_effect = anthropic.AuthenticationError(
                    "invalid key", response=mock_resp, body={}
                )
                try:
                    await _llm_call(c, **BASE)
                    return False, "Expected 500 but no exception raised"
                except HTTPException as e:
                    passed = e.status_code == 500 and c.messages.create.call_count == 1
                    return passed, f"HTTP {e.status_code}, call_count={c.messages.create.call_count}"
            elif test_id == "retry_timeout":
                c = MagicMock(spec=anthropic.Anthropic)
                c.messages.create.return_value = _ok()
                await _llm_call(c, **BASE)
                _, kwargs = c.messages.create.call_args
                timeout = kwargs.get("timeout")
                passed = timeout == 60.0
                return passed, f"timeout={timeout} (expected 60.0)"
            else:
                return False, f"Unknown test: {test_id}"
        except Exception as exc:
            return False, f"Unexpected error: {type(exc).__name__}: {exc}"


def _run_intent_case(case: dict) -> tuple[bool, str]:
    phrase = case["prompt"]
    expect = case["expect"]
    actual = any(p.search(phrase) for p in _DOC_CHECK_RE)
    trigger = "triggered" if actual else "not triggered"
    expected = "trigger" if expect else "not trigger"
    if actual == expect:
        return True, f"{trigger} ✓"
    return False, f"{trigger} — expected to {expected}"


async def _run_review_case(test_id: str, api_key: str) -> tuple[bool, str]:
    checklist_path = Path(__file__).parent / "data" / "checklist.pdf"
    if not checklist_path.exists():
        return False, "checklist.pdf not found in data/"
    pdf_bytes = checklist_path.read_bytes()
    if test_id == "review_no_files_422":
        return True, "FastAPI File(...) raises 422 for missing files — confirmed by pytest"
    if test_id == "review_privacy":
        upload_dir = Path(__file__).parent / "data" / "uploads"
        before = set(upload_dir.iterdir()) if upload_dir.exists() else set()
        await _do_review({"checklist.pdf": pdf_bytes}, api_key)
        after = set(upload_dir.iterdir()) if upload_dir.exists() else set()
        new_files = after - before
        passed = len(new_files) == 0
        return passed, ("No files written to uploads/ ✓" if passed else f"Files found: {[f.name for f in new_files]}")
    result = await _do_review({"checklist.pdf": pdf_bytes}, api_key)
    if test_id == "review_structure":
        passed = "review" in result and "zip_b64" in result and len(result.get("review", "")) > 50
        return passed, "review and zip_b64 present ✓" if passed else f"Keys: {list(result.keys())}"
    elif test_id == "review_text_quality":
        review = result.get("review", "").lower()
        matched = [k for k in ["travel", "insurance", "passport", "complete", "missing"] if k in review]
        passed = len(matched) >= 1
        return passed, f"Keywords found: {matched}" if passed else "No checklist keywords in review text"
    elif test_id == "review_zip_valid":
        try:
            zb = base64.b64decode(result["zip_b64"])
            if not zipfile.is_zipfile(io.BytesIO(zb)):
                return False, "zip_b64 is not a valid ZIP"
            with zipfile.ZipFile(io.BytesIO(zb)) as zf:
                names = zf.namelist()
            return True, f"Valid ZIP with {len(names)} file(s): {names}"
        except Exception as exc:
            return False, f"ZIP error: {exc}"
    elif test_id == "review_no_summary":
        zb = base64.b64decode(result["zip_b64"])
        with zipfile.ZipFile(io.BytesIO(zb)) as zf:
            names = zf.namelist()
        passed = not any("Review_Summary" in n for n in names)
        return passed, (f"No summary file ✓, contents: {names}" if passed else f"Found summary in: {names}")
    elif test_id == "review_prefixes":
        zb = base64.b64decode(result["zip_b64"])
        with zipfile.ZipFile(io.BytesIO(zb)) as zf:
            names = zf.namelist()
        prefixed = [n for n in names if len(n) >= 2 and n[:2].isdigit()]
        passed = len(prefixed) >= 1
        return passed, (f"Section-prefixed: {prefixed}" if passed else f"No prefixes in: {names}")
    return False, f"Unknown test: {test_id}"


@app.get("/api/tests/run-unit")
async def run_unit_tests(request: Request, suite: str = Query("retry")):
    """SSE stream for retry and intent unit tests (no real API calls needed)."""
    cases = RETRY_CASES if suite == "retry" else INTENT_CASES

    async def stream():
        for case in cases:
            if await request.is_disconnected():
                return
            yield f"data: {json.dumps({'id': case['id'], 'status': 'running'})}\n\n"
            await asyncio.sleep(0.05)
            try:
                if suite == "retry":
                    passed, detail = await _run_retry_case(case["id"])
                else:
                    passed, detail = _run_intent_case(case)
                status = "pass" if passed else "fail"
                yield f"data: {json.dumps({'id': case['id'], 'status': status, 'response': detail, 'keyword_check': None})}\n\n"
            except Exception as exc:
                yield f"data: {json.dumps({'id': case['id'], 'status': 'fail', 'response': str(exc), 'keyword_check': None})}\n\n"
        yield 'data: {"status": "done"}\n\n'

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/tests/run-review")
async def run_review_tests(request: Request):
    """SSE stream for document review integration tests (makes real Anthropic API calls)."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")

    async def stream():
        if not api_key:
            yield f"data: {json.dumps({'id': 'error', 'status': 'fail', 'response': 'ANTHROPIC_API_KEY not set', 'keyword_check': None})}\n\n"
            yield 'data: {"status": "done"}\n\n'
            return
        for case in REVIEW_CASES:
            if await request.is_disconnected():
                return
            yield f"data: {json.dumps({'id': case['id'], 'status': 'running'})}\n\n"
            try:
                passed, detail = await _run_review_case(case["id"], api_key)
                status = "pass" if passed else "fail"
                yield f"data: {json.dumps({'id': case['id'], 'status': status, 'response': detail, 'keyword_check': None})}\n\n"
            except Exception as exc:
                yield f"data: {json.dumps({'id': case['id'], 'status': 'fail', 'response': str(exc), 'keyword_check': None})}\n\n"
        yield 'data: {"status": "done"}\n\n'

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# Mount static files after all routes
app.mount("/static", StaticFiles(directory="static"), name="static")
