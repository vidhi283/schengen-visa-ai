"""
Unit tests for _llm_call retry logic.
No running server or real API key required — Anthropic client is mocked.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
import asyncio
from unittest.mock import MagicMock, patch
from fastapi import HTTPException
import anthropic

from app import _llm_call, _MAX_RETRIES


def _make_client(side_effect):
    """Return a mock Anthropic client whose messages.create raises side_effect."""
    client = MagicMock(spec=anthropic.Anthropic)
    client.messages.create.side_effect = side_effect
    return client


def _ok_client(text="ok"):
    """Return a mock client that succeeds immediately."""
    client = MagicMock(spec=anthropic.Anthropic)
    msg = MagicMock()
    msg.content = [MagicMock(text=text)]
    client.messages.create.return_value = msg
    return client


BASE_KWARGS = dict(
    model="claude-sonnet-4-6",
    max_tokens=10,
    messages=[{"role": "user", "content": "hi"}],
)


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_success_on_first_attempt():
    client = _ok_client("hello")
    msg = await _llm_call(client, **BASE_KWARGS)
    assert msg.content[0].text == "hello"
    assert client.messages.create.call_count == 1


@pytest.mark.asyncio
async def test_default_timeout_is_60s():
    client = _ok_client()
    await _llm_call(client, **BASE_KWARGS)
    _, kwargs = client.messages.create.call_args
    assert kwargs.get("timeout") == 60.0


@pytest.mark.asyncio
async def test_explicit_timeout_is_respected():
    client = _ok_client()
    await _llm_call(client, timeout=15.0, **BASE_KWARGS)
    _, kwargs = client.messages.create.call_args
    assert kwargs.get("timeout") == 15.0


# ---------------------------------------------------------------------------
# Retry behaviour
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_retries_on_rate_limit_then_succeeds():
    """Fail twice with RateLimitError, succeed on third attempt."""
    ok_msg = MagicMock()
    ok_msg.content = [MagicMock(text="answer")]
    client = MagicMock(spec=anthropic.Anthropic)
    client.messages.create.side_effect = [
        anthropic.RateLimitError("rate limited", response=MagicMock(status_code=429), body={}),
        anthropic.RateLimitError("rate limited", response=MagicMock(status_code=429), body={}),
        ok_msg,
    ]
    with patch("app.asyncio.sleep", return_value=None):
        msg = await _llm_call(client, **BASE_KWARGS)
    assert msg.content[0].text == "answer"
    assert client.messages.create.call_count == 3


@pytest.mark.asyncio
async def test_retries_on_connection_error():
    ok_msg = MagicMock()
    ok_msg.content = [MagicMock(text="ok")]
    client = MagicMock(spec=anthropic.Anthropic)
    client.messages.create.side_effect = [
        anthropic.APIConnectionError(request=MagicMock()),
        ok_msg,
    ]
    with patch("app.asyncio.sleep", return_value=None):
        msg = await _llm_call(client, **BASE_KWARGS)
    assert client.messages.create.call_count == 2


@pytest.mark.asyncio
async def test_retries_on_529_overloaded():
    ok_msg = MagicMock()
    ok_msg.content = [MagicMock(text="ok")]
    mock_resp = MagicMock()
    mock_resp.status_code = 529
    client = MagicMock(spec=anthropic.Anthropic)
    client.messages.create.side_effect = [
        anthropic.APIStatusError("overloaded", response=mock_resp, body={}),
        ok_msg,
    ]
    with patch("app.asyncio.sleep", return_value=None):
        msg = await _llm_call(client, **BASE_KWARGS)
    assert client.messages.create.call_count == 2


@pytest.mark.asyncio
async def test_exhausts_all_retries_raises_503():
    client = _make_client(
        anthropic.RateLimitError("rate limited", response=MagicMock(status_code=429), body={})
    )
    with patch("app.asyncio.sleep", return_value=None):
        with pytest.raises(HTTPException) as exc_info:
            await _llm_call(client, **BASE_KWARGS)
    assert exc_info.value.status_code == 503
    assert "temporarily unavailable" in exc_info.value.detail.lower()
    assert client.messages.create.call_count == _MAX_RETRIES


@pytest.mark.asyncio
async def test_max_retries_is_3():
    assert _MAX_RETRIES == 3


# ---------------------------------------------------------------------------
# Fail-fast behaviour (no retries)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_no_retry_on_400_bad_request():
    mock_resp = MagicMock()
    mock_resp.status_code = 400
    client = _make_client(
        anthropic.APIStatusError("bad request", response=mock_resp, body={})
    )
    with pytest.raises(HTTPException) as exc_info:
        await _llm_call(client, **BASE_KWARGS)
    assert exc_info.value.status_code == 502
    assert client.messages.create.call_count == 1  # no retries


@pytest.mark.asyncio
async def test_no_retry_on_404():
    mock_resp = MagicMock()
    mock_resp.status_code = 404
    client = _make_client(
        anthropic.APIStatusError("not found", response=mock_resp, body={})
    )
    with pytest.raises(HTTPException) as exc_info:
        await _llm_call(client, **BASE_KWARGS)
    assert exc_info.value.status_code == 502
    assert client.messages.create.call_count == 1


@pytest.mark.asyncio
async def test_auth_error_raises_500_immediately():
    mock_resp = MagicMock()
    mock_resp.status_code = 401
    client = _make_client(
        anthropic.AuthenticationError("invalid key", response=mock_resp, body={})
    )
    with pytest.raises(HTTPException) as exc_info:
        await _llm_call(client, **BASE_KWARGS)
    assert exc_info.value.status_code == 500
    assert "api_key" in exc_info.value.detail.lower() or "key" in exc_info.value.detail.lower()
    assert client.messages.create.call_count == 1
