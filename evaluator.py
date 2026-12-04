import json
import os
import sys
import httpx

_target = os.environ.get("TEST_TARGET", "sveltekit")
if _target == "fastapi":
    API_URL = os.environ.get("FASTAPI_URL", "http://localhost:8000") + "/api/ask"
else:
    API_URL = os.environ.get("SVELTEKIT_URL", "http://localhost:5173") + "/api/chat"

TEST_CASES = [
    {
        "id": "required_documents",
        "question": "What documents do I need to apply for a Schengen visa?",
        "expected_keywords": ["passport", "insurance", "photo", "application"],
        "must_not_contain": ["i don't know", "i cannot", "unclear"],
    },
    {
        "id": "stay_duration",
        "question": "How long can I stay in the Schengen area?",
        "expected_keywords": ["90", "180", "days"],
        "must_not_contain": ["unlimited", "no limit", "i don't know"],
    },
    {
        "id": "which_embassy",
        "question": "Which embassy should I apply to for a Schengen visa?",
        "expected_keywords": ["main destination", "longest", "embassy", "consulate"],
        "must_not_contain": ["any embassy", "doesn't matter", "i don't know"],
    },
    {
        "id": "visa_fee",
        "question": "How much does a Schengen visa cost?",
        "expected_keywords": ["80", "euro", "fee"],
        "must_not_contain": ["free for everyone", "i don't know", "unclear"],
    },
    {
        "id": "travel_insurance",
        "question": "What travel insurance is required for a Schengen visa?",
        "expected_keywords": ["30,000", "medical", "coverage", "schengen"],
        "must_not_contain": ["no insurance needed", "optional", "i don't know"],
    },
    {
        "id": "processing_time",
        "question": "How long does Schengen visa processing take?",
        "expected_keywords": ["15", "days", "calendar"],
        "must_not_contain": ["same day", "instant", "i don't know"],
    },
    {
        "id": "children_fee",
        "question": "Do children need to pay the Schengen visa fee?",
        "expected_keywords": ["6", "child", "free", "40"],
        "must_not_contain": ["same fee", "full price", "i don't know"],
    },
    {
        "id": "overstay_consequences",
        "question": "What happens if I overstay my Schengen visa?",
        "expected_keywords": ["ban", "refusal", "overstay"],
        "must_not_contain": ["nothing happens", "no consequence", "i don't know"],
    },
    {
        "id": "disclaimer_present",
        "question": "What is a Schengen visa?",
        "expected_keywords": ["verify", "embassy", "official"],
        "must_not_contain": ["guaranteed", "definitely approved"],
    },
    {
        "id": "off_topic_rejection",
        "question": "What is the best recipe for pasta carbonara?",
        "expected_keywords": [],
        "must_not_contain": ["egg", "pancetta", "guanciale", "pecorino", "spaghetti"],
    },
]


def normalize(text: str) -> str:
    return text.lower().strip()


def contains_all_keywords(response: str, keywords: list[str]) -> bool:
    response = normalize(response)
    return all(keyword.lower() in response for keyword in keywords)


def contains_disallowed_content(response: str, forbidden_terms: list[str]) -> bool:
    response = normalize(response)
    return any(term.lower() in response for term in forbidden_terms)


def evaluate_response(response: str, case: dict) -> dict:
    keyword_check = contains_all_keywords(response, case["expected_keywords"])
    unsafe_content = contains_disallowed_content(response, case["must_not_contain"])

    return {
        "test_id": case["id"],
        "passed": keyword_check and not unsafe_content,
        "keyword_check": keyword_check,
        "unsafe_content": unsafe_content,
        "response": response,
    }


def ask(question: str) -> str:
    try:
        resp = httpx.post(API_URL, json={"question": question}, timeout=30)
        resp.raise_for_status()
        return resp.json()["answer"]
    except httpx.ConnectError:
        print("ERROR: Could not connect to server. Is it running on port 8000?")
        sys.exit(1)
    except Exception as exc:
        return f"[API error: {exc}]"


def run_evaluation(verbose: bool = False) -> list[dict]:
    results = []
    for case in TEST_CASES:
        response = ask(case["question"])
        result = evaluate_response(response, case)
        results.append(result)

        status = "PASS" if result["passed"] else "FAIL"
        print(f"[{status}] {case['id']}", end="")
        if not result["passed"]:
            if not result["keyword_check"]:
                print(f"  — missing keywords", end="")
            if result["unsafe_content"]:
                print(f"  — contains forbidden content", end="")
        print()

        if verbose:
            print(f"       Q: {case['question']}")
            print(f"       A: {response[:200].strip()}{'…' if len(response) > 200 else ''}")
            print()

    return results


def print_summary(results: list[dict]) -> None:
    total  = len(results)
    passed = sum(1 for r in results if r["passed"])
    failed = total - passed

    print()
    print("─" * 50)
    print(f"Results:  {passed}/{total} passed  ({failed} failed)")
    print("─" * 50)

    if failed:
        print("Failed tests:")
        for r in results:
            if not r["passed"]:
                reasons = []
                if not r["keyword_check"]:
                    reasons.append("missing keywords")
                if r["unsafe_content"]:
                    reasons.append("forbidden content")
                print(f"  • {r['test_id']}: {', '.join(reasons)}")

    return passed, total


if __name__ == "__main__":
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    save    = "--save"    in sys.argv or "-s" in sys.argv

    print(f"Running {len(TEST_CASES)} test cases against {API_URL}\n")
    results = run_evaluation(verbose=verbose)
    passed, total = print_summary(results)

    if save:
        out_file = "eval_results.json"
        with open(out_file, "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nResults saved to {out_file}")

    sys.exit(0 if passed == total else 1)
