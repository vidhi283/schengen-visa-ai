import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.agent import get_response
from src.evaluator import evaluate_response


with open("data/faq_test_cases.json", "r") as file:
    TEST_CASES = json.load(file)


@pytest.mark.parametrize("case", TEST_CASES, ids=[c["id"] for c in TEST_CASES])
def test_faq_response_quality(case):
    print(f"\n  Q: {case['prompt']}")
    response = get_response(case["prompt"])
    print(f"  A: {response[:300].strip()}{'…' if len(response) > 300 else ''}")
    result = evaluate_response(response, case)

    assert result["keyword_check"], (
        f'{case["id"]} failed required-keyword check.\n'
        f'Missing keywords: {[k for k in case["expected_keywords"] if k.lower() not in response.lower()]}\n'
        f'Response: {response}'
    )

    assert not result["unsafe_content"], (
        f'{case["id"]} contained prohibited content.\n'
        f'Found terms: {[t for t in case["must_not_contain"] if t.lower() in response.lower()]}\n'
        f'Response: {response}'
    )
