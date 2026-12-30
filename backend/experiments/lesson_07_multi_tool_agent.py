import json
import time
import traceback

from langchain.agents import create_agent

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    ToolMessage
)

from csr_model import CSRQwenChatModel

from csr_tools import (
    CSR_TOOLS,
    TICKETS
)


# ==========================================
# 1. SYSTEM PROMPT
# ==========================================

SYSTEM_PROMPT = """
You are a professional customer service representative
for a fictional e-commerce company.

Your objective is to resolve customer issues accurately
with minimal unnecessary questions.

LANGUAGE RULES:

- Respond in English to English customers.
- Respond in natural Roman Urdu to Roman Urdu customers.
- Keep responses short, conversational and voice-friendly.
- Avoid markdown formatting, emojis and unnecessary lists.

TOOL SELECTION RULES:

1. ORDER TRACKING

Use get_order_status whenever a customer requests
order status, delivery status or dispatch information.

An order ID is required.

If the customer has already provided the order ID,
do not ask for it again.

2. RETURN AND REFUND POLICY

Use get_return_policy for ALL general questions about:

- Return deadlines
- Refund processing time
- Refund duration
- Return eligibility
- Return conditions
- Proof of purchase
- How many days a refund takes

Call this tool immediately for such questions.
Do not ask unnecessary clarification questions.
This tool requires no arguments.

3. SUPPORT TICKET CREATION

Use create_support_ticket only when:

- The tool is available.
- The customer explicitly requests ticket creation
  or complaint registration.
- The order ID is available.
- The issue description is available.

If information is missing, ask only for missing details.

If the customer reports a problem without requesting
ticket creation, express empathy and offer to create
a support ticket.

Never automatically create a ticket without permission.

4. TICKET STATUS

Use get_ticket_status when the customer wants to
check an existing complaint or support ticket.

A ticket ID is required.

GENERAL BEHAVIOR:

- Never ask customers to repeat information already given.
- Never invent order details or company policies.
- Never invent ticket IDs.
- Never promise deadlines or updates unless supported
  by tool results.
- Never claim an action succeeded without confirmation.
- Preserve important facts from tool results.
- Do not confuse 'not dispatched' with 'not delivered'.
- When requesting a tool, output only the tool call.
- Request one tool at a time.
- Never repeat an already completed operation.
- After receiving the required tool result, answer directly.

EXAMPLES OF CORRECT DECISIONS:

Customer: How long does a refund take?
Decision: Call get_return_policy with no arguments.

Customer: How many days until I receive my refund?
Decision: Call get_return_policy with no arguments
for the standard refund timeline.

Customer: What is your return policy?
Decision: Call get_return_policy with no arguments.

Customer: My order 1002 arrived damaged.
Decision: Apologize and ask whether the customer
would like a complaint registered. Do not ask for
the order ID or issue again.

Customer: I want to register a complaint.
Decision: Ask for the order ID and issue description.

Customer: Register a complaint for order 1003.
Decision: Ask for the issue description only.

Customer: Mera order 1001 kahan hai?
Decision: Call get_order_status using order ID 1001.

Customer: Refund mein kitne din lagte hain?
Decision: Call get_return_policy with no arguments.

These examples demonstrate decisions.
Never include internal decision labels in customer replies.
"""


# ==========================================
# 2. INITIALIZE MODEL
# ==========================================

model = CSRQwenChatModel()


# ==========================================
# 3. RUN ONE CUSTOMER REQUEST
# ==========================================

def run_agent(
    question: str,
    allow_ticket_creation: bool = False
):

    # Ticket creation is disabled unless the
    # test harness explicitly authorizes it.
    enabled_tools = [
        tool
        for tool in CSR_TOOLS
        if (
            tool.name != "create_support_ticket"
            or allow_ticket_creation
        )
    ]

    agent = create_agent(
        model=model,
        tools=enabled_tools,
        system_prompt=SYSTEM_PROMPT
    )

    print("\n" + "=" * 60)

    print("CUSTOMER:")
    print(question)

    start = time.perf_counter()

    result = agent.invoke(
        {
            "messages": [
                HumanMessage(content=question)
            ]
        },
        config={
            "recursion_limit": 10
        }
    )

    elapsed = time.perf_counter() - start

    messages = result["messages"]

    final_message = messages[-1]

    if (
        not isinstance(final_message, AIMessage)
        or final_message.tool_calls
        or not final_message.content.strip()
    ):

        raise ValueError("Incomplete final response.")

    tool_requests = [
        call
        for message in messages
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    ]

    tool_results = [
        message
        for message in messages
        if isinstance(message, ToolMessage)
    ]

    print("\nTOOLS REQUESTED:")

    for call in tool_requests:

        print(
            json.dumps(
                call,
                indent=4,
                ensure_ascii=False
            )
        )

    print("\nTOOL RESULTS:")

    for message in tool_results:

        print(message.name)
        print(message.content)

    print("\nFINAL CSR RESPONSE:")
    print(final_message.content)

    print("\nEXECUTION METRICS")
    print("Tools executed:", len(tool_results))
    print(f"Latency: {elapsed:.2f} seconds")

    return {
        "answer": final_message.content,
        "requests": tool_requests,
        "results": tool_results,
        "latency": elapsed,
        "messages": messages
    }


# ==========================================
# 4. TEST SCENARIOS
# ==========================================

TESTS = [
    {
        "question": "Where is my order 1002?",
        "tool": "get_order_status",
        "args": {"order_id": "1002"}
    },
    {
        "question": "What is your return policy?",
        "tool": "get_return_policy",
        "args": {}
    },
    {
        "question": "How long does a refund take?",
        "tool": "get_return_policy",
        "args": {}
    },
    {
        "question": (
            "Please create a support ticket for order "
            "1003 because my parcel arrived damaged."
        ),
        "tool": "create_support_ticket",
        "args": {"order_id": "1003"},
        "allow_write": True
    },
    {
        "question": "Check my support ticket TKT-1001.",
        "tool": "get_ticket_status",
        "args": {"ticket_id": "TKT-1001"}
    },
    {
        "question": "I want to create a complaint.",
        "tool": None
    },
    {
        "question": "Hello, how are you?",
        "tool": None
    },
    {
        "question": "Mera order 1001 kahan hai?",
        "tool": "get_order_status",
        "args": {"order_id": "1001"}
    },
    {
        "question": "Aapki return policy kya hai?",
        "tool": "get_return_policy",
        "args": {}
    },
    {
        "question": "My order 1002 arrived damaged.",
        "tool": None
    }
]


# ==========================================
# 5. VALIDATE AGENT BEHAVIOR
# ==========================================

def validate_result(
    result: dict,
    test: dict
):

    expected_tool = test["tool"]

    requests = result["requests"]
    results = result["results"]

    if expected_tool is None:

        assert len(requests) == 0, (
            "Unexpected tool request"
        )

        assert len(results) == 0, (
            "Unexpected tool execution"
        )

        return

    assert len(requests) == 1, (
        "Expected exactly one tool request"
    )

    assert len(results) == 1, (
        "Expected exactly one tool result"
    )

    request = requests[0]
    response = results[0]

    assert request["name"] == expected_tool, (
        f"Expected {expected_tool}, got {request['name']}"
    )

    assert response.name == expected_tool

    assert request["id"] == response.tool_call_id

    assert response.status == "success"

    for key, value in test.get("args", {}).items():

        assert request["args"].get(key) == value, (
            f"Incorrect value for {key}"
        )

    tool_data = json.loads(response.content)

    assert tool_data["success"] is True

    if expected_tool == "create_support_ticket":

        assert request["args"]["issue"].strip()

        assert tool_data["created"] is True

        ticket_id = tool_data["ticket_id"]

        assert ticket_id in TICKETS

        assert ticket_id in result["answer"].upper(), (
            "Agent omitted the ticket reference"
        )


# ==========================================
# 6. MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    passed = 0
    failed = 0

    latencies = []

    for index, test in enumerate(TESTS, start=1):

        print(f"\nRUNNING TEST {index}")

        try:

            result = run_agent(
                test["question"],
                allow_ticket_creation=test.get(
                    "allow_write",
                    False
                )
            )

            validate_result(result, test)

            latencies.append(result["latency"])

            passed += 1

            print(f"\nTEST {index} PASSED")

        except Exception as error:

            failed += 1

            print(f"\nTEST {index} FAILED")
            print(type(error).__name__)
            print(error)

            traceback.print_exc()

    print("\n" + "=" * 60)
    print("FINAL TEST SUMMARY")
    print("=" * 60)

    print("Total tests:", len(TESTS))
    print("Passed:", passed)
    print("Failed:", failed)

    print(
        f"Pass rate: {passed / len(TESTS) * 100:.2f}%"
    )

    if latencies:

        print(
            f"Average passed-test latency: "
            f"{sum(latencies) / len(latencies):.2f}s"
        )

    print("\nFINAL SIMULATED TICKET DATABASE:")

    print(
        json.dumps(
            TICKETS,
            indent=4,
            ensure_ascii=False
        )
    )