"""
Unit tests for the document-checker intent detection patterns.
No server or API key required.

The patterns mirror DOC_CHECK_PATTERNS in frontend/src/routes/+page.svelte.
If you update the frontend patterns, update PATTERNS here too.
"""
import re
import pytest

PATTERNS = [
    re.compile(r, re.I) for r in [
        r"check.*doc",    r"doc.*check",
        r"verify.*doc",   r"doc.*verif",
        r"review.*doc",   r"doc.*review",
        r"check.*paper",  r"paper.*check",
        r"check.*file",   r"upload.*doc",
        r"missing.*doc",  r"doc.*missing",
        r"what.*doc",     r"which.*doc",
        r"documents? (i |do i |should i )?need",
        r"comprobar.*documento",
        r"vérif.*document",
        r"दस्तावेज़",
    ]
]


def wants_doc_check(text: str) -> bool:
    return any(p.search(text) for p in PATTERNS)


# ---------------------------------------------------------------------------
# Should TRIGGER the doc-checker card
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("phrase", [
    # English — direct
    "can you check my documents",
    "check my documents please",
    "how do I check my documents",
    "I want to verify my documents",
    "can you review my documents",
    "document review",
    "my documents are missing",
    "check my papers",
    "which documents do I need",
    "what documents do I need",
    "what documents should I need for a visa",
    "what documents do I need to apply",
    "I need to upload documents",
    "upload my documents",
    "are any documents missing",
    "which doc should I bring",
    "what docs do I need",
    # Spanish
    "quiero comprobar mis documentos",
    # French
    "comment vérifier mes documents",
    # Hindi
    "दस्तावेज़ चाहिए",
])
def test_triggers_doc_checker(phrase):
    assert wants_doc_check(phrase), f"Expected intent detected for: {phrase!r}"


# ---------------------------------------------------------------------------
# Should NOT trigger the doc-checker card
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("phrase", [
    "how long can I stay in Schengen",
    "what is the visa fee",
    "how much does it cost",
    "which embassy should I apply to",
    "processing time",
    "90 days rule",
    "can I extend my visa",
    "do I need a transit visa",
    "what is a Schengen visa",
    "best recipe for pasta carbonara",
    "hello",
    "thank you",
    "I already have all my papers ready",   # "papers" alone without check/verify
    "my visa was rejected",
])
def test_does_not_trigger_doc_checker(phrase):
    assert not wants_doc_check(phrase), f"Expected NO intent for: {phrase!r}"


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_case_insensitive():
    assert wants_doc_check("CHECK MY DOCUMENTS")
    assert wants_doc_check("Check My Documents")


def test_empty_string_does_not_trigger():
    assert not wants_doc_check("")


def test_partial_word_match():
    # "documentary" should NOT trigger — but "document" should
    assert wants_doc_check("what documents do I need")
    # "documented" contains "document" — acceptable false positive for UX
    # (we prefer to show the card rather than miss it)
