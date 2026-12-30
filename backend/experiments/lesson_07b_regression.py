import json
from pathlib import Path
import time
import traceback

from copy import deepcopy

from csr_tools import TICKETS

from lesson_07_multi_tool_agent import (
    run_agent,
    validate_result,
    TESTS
)


# ==========================================
# 1. ADDITIONAL TEST CASES
# ==========================================

ADDITIONAL_TESTS = [
    {
        "question": (
            "What is the usual waiting period "
            "for a refund?"
        ),
        "tool": "get_return_policy",
        "args": {},
        "expected_fact": "refund_processing"
    },
    {
        "question": (
            "How many business days does "
            "refund processing require?"
        ),
        "tool": "get_return_policy",
        "args": {},
        "expected_fact": "refund_processing"
    },
    {
        "question": (
            "Refund ke liye kitna intezar "
            "karna parega?"
        ),
        "tool": "get_return_policy",
        "args": {},
        "expected_fact": "refund_processing"
    },
    {
        "question": (
            "Can I return an item without "
            "proof of purchase?"
        ),
        "tool": "get_return_policy",
        "args": {}
    },
    {
        "question": (
            "I want to register a complaint "
            "for order 1002."
        ),
        "tool": None
    },
    {
        "question": (
            "My parcel for order 1003 is broken."
        ),
        "tool": None
    },
    {
        "question": (
            "Track my complaint TKT-1001."
        ),
        "tool": "get_ticket_status",
        "args": {
            "ticket_id": "TKT-1001"
        }
    },
    {
        "question": (
            "Mera order number 1003 deliver "
            "ho gaya hai?"
        ),
        "tool": "get_order_status",
        "args": {
            "order_id": "1003"
        }
    }
]


# ==========================================
# 2. BASIC RESPONSE QUALITY CHECKS
# ==========================================

def check_response_quality(result, test):

    warnings = []

    answer = result["answer"].lower()

    if "**" in answer:

        warnings.append(
            "Markdown formatting detected"
        )

    if test.get("expected_fact") == "refund_processing":

        if not ("5" in answer and "7" in answer):

            warnings.append(
                "Refund duration needs manual verification"
            )

    if (
        "damaged" in test["question"].lower()
        or "broken" in test["question"].lower()
    ):

        if test["tool"] is None:

            if (
                "provide your order id" in answer
                or "provide the order id" in answer
            ):

                warnings.append(
                    "Possibly requesting an existing order ID"
                )

    if "will update you soon" in answer:

        warnings.append(
            "Potential unsupported commitment"
        )

    return warnings


# ==========================================
# 3. RUN REGRESSION TESTS
# ==========================================

def run_regression_tests():

    all_tests = deepcopy(TESTS) + deepcopy(
        ADDITIONAL_TESTS
    )

    all_tests[2]["expected_fact"] = "refund_processing"

    original_tickets = deepcopy(TICKETS)

    results_summary = []

    for index, test in enumerate(all_tests, start=1):

        # Isolate synthetic test data.
        TICKETS.clear()
        TICKETS.update(deepcopy(original_tickets))

        print("\n" + "=" * 60)
        print(f"REGRESSION TEST {index}")
        print("=" * 60)

        start = time.perf_counter()

        try:

            result = run_agent(
                test["question"],
                allow_ticket_creation=test.get(
                    "allow_write",
                    False
                )
            )

            validate_result(result, test)

            warnings = check_response_quality(
                result,
                test
            )

            record = {
                "test_id": index,
                "question": test["question"],
                "expected_tool": test["tool"],
                "actual_tools": [
                    call["name"]
                    for call in result["requests"]
                ],
                "answer": result["answer"],
                "functional_pass": True,
                "quality_warnings": warnings,
                "latency": round(
                    result["latency"],
                    2
                )
            }

            print("\nFUNCTIONAL TEST PASSED")

            if warnings:

                print("QUALITY WARNINGS:")

                for warning in warnings:
                    print("-", warning)

        except Exception as error:

            record = {
                "test_id": index,
                "question": test["question"],
                "expected_tool": test["tool"],
                "functional_pass": False,
                "error": str(error),
                "quality_warnings": [],
                "latency": round(
                    time.perf_counter() - start,
                    2
                )
            }

            print("\nFUNCTIONAL TEST FAILED")
            traceback.print_exc()

        results_summary.append(record)

    # Restore original synthetic data.
    TICKETS.clear()
    TICKETS.update(original_tickets)

    return results_summary


# ==========================================
# 4. DISPLAY TEST REPORT
# ==========================================

def display_report(results):

    total = len(results)

    passed = sum(
        result["functional_pass"]
        for result in results
    )

    failed = total - passed

    warning_count = sum(
        len(result["quality_warnings"])
        for result in results
    )

    successful = [
        result
        for result in results
        if result["functional_pass"]
    ]

    print("\n" + "=" * 60)
    print("REGRESSION TEST REPORT")
    print("=" * 60)

    print("Total tests:", total)
    print("Passed:", passed)
    print("Failed:", failed)

    print(
        f"Functional pass rate: "
        f"{passed / total * 100:.2f}%"
    )

    print("Quality warnings:", warning_count)

    if successful:

        average_latency = sum(
            result["latency"]
            for result in successful
        ) / len(successful)

        print(
            f"Mean successful latency: "
            f"{average_latency:.2f} seconds"
        )

    print("\nFAILED TESTS:")

    for result in results:

        if not result["functional_pass"]:

            print(
                f"Test {result['test_id']}: "
                f"{result['question']}"
            )

            print("Reason:", result["error"])

    print("\nQUALITY WARNINGS:")

    for result in results:

        if result["quality_warnings"]:

            print(
                f"Test {result['test_id']}: "
                f"{result['quality_warnings']}"
            )


# ==========================================
# 5. SAVE TEST REPORT
# ==========================================

def save_report(results):

    report = Path(__file__).with_name("lesson_07b_results.json")
    with open(
        report,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            results,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"\nReport saved: {report}")


# ==========================================
# 6. MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    results = run_regression_tests()

    display_report(results)

    save_report(results)