"""
Integration tests for POST /api/review.
Requires the FastAPI backend running on port 8000 with ANTHROPIC_API_KEY set.
Skip automatically when the server is not reachable.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import base64
import io
import zipfile
import pytest
import httpx

BASE_URL = os.environ.get("FASTAPI_URL", "http://localhost:8000")
REVIEW_URL = f"{BASE_URL}/api/review"
CHECKLIST_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "checklist.pdf")


def _server_available() -> bool:
    try:
        httpx.get(f"{BASE_URL}/api/documents", timeout=3).raise_for_status()
        return True
    except Exception:
        return False


skip_no_server = pytest.mark.skipif(
    not _server_available(),
    reason="FastAPI backend not running — start with: python3 -m uvicorn app:app --port 8000",
)


def _pdf_file(filename: str, data: bytes):
    """Return an httpx file tuple: (field, (filename, bytes, content_type))."""
    return ("files", (filename, data, "application/pdf"))


def _post_review(pdf_files: list[tuple[str, bytes]]) -> httpx.Response:
    """POST to /api/review. pdf_files is a list of (filename, bytes)."""
    return httpx.post(
        REVIEW_URL,
        files=[_pdf_file(name, data) for name, data in pdf_files],
        timeout=120,
    )


# ---------------------------------------------------------------------------
# Response structure
# ---------------------------------------------------------------------------

@skip_no_server
def test_review_returns_review_and_zip():
    with open(CHECKLIST_PATH, "rb") as f:
        pdf_bytes = f.read()
    res = _post_review([("checklist.pdf", pdf_bytes)])
    assert res.status_code == 200, res.text
    data = res.json()
    assert "review" in data, "Response missing 'review' field"
    assert "zip_b64" in data, "Response missing 'zip_b64' field"
    assert isinstance(data["review"], str) and len(data["review"]) > 50
    assert isinstance(data["zip_b64"], str) and len(data["zip_b64"]) > 100


@skip_no_server
def test_review_text_contains_checklist_sections():
    with open(CHECKLIST_PATH, "rb") as f:
        pdf_bytes = f.read()
    res = _post_review([("checklist.pdf", pdf_bytes)])
    assert res.status_code == 200
    review = res.json()["review"].lower()
    assert any(kw in review for kw in ["travel", "insurance", "passport", "✅", "❌", "⚠️", "complete", "missing"])


# ---------------------------------------------------------------------------
# ZIP validity
# ---------------------------------------------------------------------------

@skip_no_server
def test_zip_is_valid_and_contains_files():
    with open(CHECKLIST_PATH, "rb") as f:
        pdf_bytes = f.read()
    res = _post_review([("checklist.pdf", pdf_bytes)])
    assert res.status_code == 200
    zip_bytes = base64.b64decode(res.json()["zip_b64"])
    assert zipfile.is_zipfile(io.BytesIO(zip_bytes)), "zip_b64 is not a valid ZIP"
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = zf.namelist()
    assert len(names) >= 1, "ZIP should contain at least one file"


@skip_no_server
def test_zip_does_not_contain_review_summary():
    """The review summary txt was removed from ZIP at user request."""
    with open(CHECKLIST_PATH, "rb") as f:
        pdf_bytes = f.read()
    res = _post_review([("checklist.pdf", pdf_bytes)])
    assert res.status_code == 200
    zip_bytes = base64.b64decode(res.json()["zip_b64"])
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = zf.namelist()
    assert not any("Review_Summary" in n for n in names), (
        f"ZIP should not contain review summary file, got: {names}"
    )


@skip_no_server
def test_zip_filenames_have_section_prefix():
    """Files in the ZIP should be renamed with a checklist section number prefix."""
    with open(CHECKLIST_PATH, "rb") as f:
        pdf_bytes = f.read()
    res = _post_review([("checklist.pdf", pdf_bytes)])
    assert res.status_code == 200
    zip_bytes = base64.b64decode(res.json()["zip_b64"])
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = zf.namelist()
    prefixed = [n for n in names if n[:2].isdigit()]
    assert len(prefixed) >= 1, f"Expected section-prefixed filenames, got: {names}"


@skip_no_server
def test_zip_multiple_files_all_included():
    with open(CHECKLIST_PATH, "rb") as f:
        pdf_bytes = f.read()
    res = _post_review([
        ("passport.pdf", pdf_bytes),
        ("insurance.pdf", pdf_bytes),
    ])
    assert res.status_code == 200
    zip_bytes = base64.b64decode(res.json()["zip_b64"])
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = zf.namelist()
    assert len(names) == 2, f"Expected 2 files in ZIP, got {len(names)}: {names}"


@skip_no_server
def test_zip_file_bytes_match_original():
    """ZIP entries should contain the original file bytes unchanged."""
    with open(CHECKLIST_PATH, "rb") as f:
        pdf_bytes = f.read()
    res = _post_review([("passport.pdf", pdf_bytes)])
    assert res.status_code == 200
    zip_bytes = base64.b64decode(res.json()["zip_b64"])
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        name = zf.namelist()[0]
        stored = zf.read(name)
    assert stored == pdf_bytes, "ZIP file bytes do not match original upload"


# ---------------------------------------------------------------------------
# Privacy: nothing stored after request
# ---------------------------------------------------------------------------

@skip_no_server
def test_no_file_written_to_uploads_dir():
    upload_dir = os.path.join(os.path.dirname(__file__), "..", "data", "uploads")
    before = set(os.listdir(upload_dir)) if os.path.isdir(upload_dir) else set()

    with open(CHECKLIST_PATH, "rb") as f:
        pdf_bytes = f.read()
    _post_review([("secret_passport.pdf", pdf_bytes)])

    after = set(os.listdir(upload_dir)) if os.path.isdir(upload_dir) else set()
    new_files = after - before
    assert "secret_passport.pdf" not in new_files, (
        f"Uploaded file was written to disk: {new_files}"
    )


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

@skip_no_server
def test_no_files_returns_422():
    res = httpx.post(REVIEW_URL, timeout=10)
    assert res.status_code == 422, f"Expected 422 for missing files, got {res.status_code}"


@skip_no_server
def test_non_pdf_still_returns_review():
    """Non-PDF files are handled gracefully — text extraction fails but review continues."""
    res = httpx.post(
        REVIEW_URL,
        files=[("files", ("text_file.txt", b"not a pdf", "text/plain"))],
        timeout=120,
    )
    assert res.status_code == 200
    data = res.json()
    assert "review" in data
