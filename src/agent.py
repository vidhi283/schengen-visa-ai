import os
import httpx

# Tests can target the SvelteKit frontend (default) or the FastAPI backend directly.
# Set TEST_TARGET=fastapi to bypass the SvelteKit proxy layer.
_target = os.environ.get("TEST_TARGET", "sveltekit")

if _target == "fastapi":
    API_URL = os.environ.get("FASTAPI_URL", "http://localhost:8000") + "/api/ask"
    _field = "answer"
else:
    API_URL = os.environ.get("SVELTEKIT_URL", "http://localhost:5173") + "/api/chat"
    _field = "answer"


def get_response(prompt: str, timeout: int = 30) -> str:
    """Send a question to the running Visa Assistant and return the answer text."""
    try:
        resp = httpx.post(API_URL, json={"question": prompt}, timeout=timeout)
        resp.raise_for_status()
        return resp.json()[_field]
    except httpx.ConnectError:
        if _target == "fastapi":
            hint = "Start the FastAPI backend:\n  python3 -m uvicorn app:app --reload --port 8000"
        else:
            hint = (
                "Start both servers:\n"
                "  python3 -m uvicorn app:app --reload --port 8000  # FastAPI backend\n"
                "  cd frontend && npm run dev                        # SvelteKit frontend"
            )
        raise RuntimeError(f"Cannot connect to {API_URL}\n{hint}")
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(f"API returned {exc.response.status_code}: {exc.response.text}")
