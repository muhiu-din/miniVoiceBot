import json
import time

from langchain.agents import create_agent

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    ToolMessage
)

from langgraph.checkpoint.memory import InMemorySaver

from csr_model import CSRQwenChatModel

from csr_tools import CSR_TOOLS

from lesson_07_multi_tool_agent import SYSTEM_PROMPT


# ==========================================
# 1. INITIALIZE MODEL
# ==========================================

print("\nInitializing CSR model...")

model = CSRQwenChatModel()


# ==========================================
# 2. INITIALIZE MEMORY
# ==========================================

memory = InMemorySaver()


# ==========================================
# 3. ENABLE READ-ONLY TOOLS
# ==========================================

enabled_tools = [
    tool
    for tool in CSR_TOOLS
    if tool.name != "create_support_ticket"
]


# ==========================================
# 4. ADD MEMORY INSTRUCTIONS
# ==========================================

MEMORY_SYSTEM_PROMPT = SYSTEM_PROMPT + """

CONVERSATION MEMORY RULES:

- Use information already provided by the customer
  during the current conversation.

- If you asked for an order ID and the customer
  replies with a number, treat that number as the
  requested order ID.

- Resolve follow-up questions using conversation
  history and previous tool results.

- If a customer corrects an order ID, use the
  corrected order ID.

- Do not confuse order IDs with ticket IDs.

- Do not repeatedly ask for information that
  has already been provided.

- Never pretend to remember information that
  is not present in this conversation.

- Respond in the language of the customer's
  latest substantive message.

- Ticket creation is disabled in this experiment.
  Never claim that a ticket has been created.
"""


# ==========================================
# 5. CREATE MEMORY-ENABLED AGENT
# ==========================================

agent = create_agent(
    model=model,
    tools=enabled_tools,
    system_prompt=MEMORY_SYSTEM_PROMPT,
    checkpointer=memory
)

print("Memory-enabled agent initialized.")


# ==========================================
# 6. BUILD THREAD CONFIGURATION
# ==========================================

def get_config(thread_id: str):

    return {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 10
    }


# ==========================================
# 7. SEND CUSTOMER MESSAGE
# ==========================================

def send_message(
    thread_id: str,
    customer_message: str
):

    print("\n" + "=" * 60)

    print("THREAD:", thread_id)
    print("CUSTOMER:", customer_message)

    config = get_config(thread_id)

    previous_state = agent.get_state(config)

    previous_messages = previous_state.values.get(
        "messages",
        []
    )

    previous_count = len(previous_messages)

    start_time = time.perf_counter()

    result = agent.invoke(
        {
            "messages": [
                HumanMessage(
                    content=customer_message
                )
            ]
        },
        config=config
    )

    elapsed = time.perf_counter() - start_time

    all_messages = result["messages"]

    new_messages = all_messages[previous_count:]

    final_message = all_messages[-1]

    if not isinstance(final_message, AIMessage):

        raise ValueError(
            "Expected a final AIMessage."
        )

    if final_message.tool_calls:

        raise ValueError(
            "Agent ended with pending tool calls."
        )

    if not final_message.content.strip():

        raise ValueError(
            "Agent returned an empty response."
        )

    tool_requests = [
        call
        for message in new_messages
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    ]

    tool_results = [
        message
        for message in new_messages
        if isinstance(message, ToolMessage)
    ]

    print("\nFINAL RESPONSE:")
    print(final_message.content)

    print("\nMEMORY METRICS")

    print("Previous messages:", previous_count)
    print("New messages:", len(new_messages))
    print("Total messages:", len(all_messages))

    print("Tools executed:", len(tool_results))
    print(f"Latency: {elapsed:.2f} seconds")

    if tool_requests:

        print("\nTOOL REQUESTS:")

        print(
            json.dumps(
                tool_requests,
                indent=4,
                ensure_ascii=False
            )
        )

    if tool_results:

        print("\nTOOL RESULTS:")

        for tool_result in tool_results:

            print(tool_result.name)
            print(tool_result.content)

    return {
        "answer": final_message.content,
        "messages": all_messages,
        "new_messages": new_messages,
        "requests": tool_requests,
        "results": tool_results,
        "latency": elapsed,
        "previous_count": previous_count
    }


# ==========================================
# 8. INSPECT SAVED MEMORY
# ==========================================

def inspect_memory(thread_id: str):

    config = get_config(thread_id)

    snapshot = agent.get_state(config)

    messages = snapshot.values.get(
        "messages",
        []
    )

    print("\n" + "=" * 60)

    print("SAVED MEMORY FOR:", thread_id)

    print("TOTAL SAVED MESSAGES:", len(messages))

    for index, message in enumerate(
        messages,
        start=1
    ):

        print("\n" + "-" * 40)

        print(
            f"{index}. {type(message).__name__}"
        )

        if message.content:

            print(message.content)

        if (
            isinstance(message, AIMessage)
            and message.tool_calls
        ):

            print(
                json.dumps(
                    message.tool_calls,
                    indent=4
                )
            )

    return messages


# ==========================================
# 9. VERIFY ORDER LOOKUP
# ==========================================

def check_order_lookup(
    result: dict,
    expected_order_id: str
):

    assert len(result["requests"]) == 1, (
        "Expected one order lookup."
    )

    assert len(result["results"]) == 1, (
        "Expected one tool result."
    )

    request = result["requests"][0]

    response = result["results"][0]

    assert request["name"] == "get_order_status"

    assert request["args"]["order_id"] == expected_order_id

    assert response.tool_call_id == request["id"]

    data = json.loads(response.content)

    assert data["success"] is True

    assert data["order_id"] == expected_order_id


# ==========================================
# 10. MAIN TESTS
# ==========================================

if __name__ == "__main__":

    # --------------------------------------
    # TEST 1: CUSTOMER A
    # --------------------------------------

    print("\nTEST 1: START CUSTOMER A CALL")

    a1 = send_message(
        "call_001",
        "Where is my order?"
    )

    assert a1["previous_count"] == 0
    assert len(a1["requests"]) == 0

    print("\nTEST 1 PASSED")


    # --------------------------------------
    # TEST 2: CUSTOMER B
    # --------------------------------------

    print("\nTEST 2: START CUSTOMER B CALL")

    b1 = send_message(
        "call_002",
        "What is your return policy?"
    )

    assert b1["previous_count"] == 0

    assert len(b1["requests"]) == 1

    assert (
        b1["requests"][0]["name"]
        == "get_return_policy"
    )

    print("\nTEST 2 PASSED")


    # --------------------------------------
    # TEST 3: CONTINUE CUSTOMER A
    # --------------------------------------

    print("\nTEST 3: CUSTOMER A PROVIDES ORDER ID")

    a2 = send_message(
        "call_001",
        "1002"
    )

    assert a2["previous_count"] == len(
        a1["messages"]
    )

    check_order_lookup(a2, "1002")

    print("\nTEST 3 PASSED")


    # --------------------------------------
    # TEST 4: CUSTOMER A FOLLOW-UP
    # --------------------------------------

    print("\nTEST 4: FOLLOW-UP QUESTION")

    a3 = send_message(
        "call_001",
        "When will it arrive?"
    )

    assert a3["previous_count"] == len(
        a2["messages"]
    )

    assert "tomorrow" in a3["answer"].lower(), (
        "Expected delivery information from order 1002."
    )

    print("\nTEST 4 PASSED")


    # --------------------------------------
    # TEST 5: CUSTOMER B FOLLOW-UP
    # --------------------------------------

    print("\nTEST 5: CUSTOMER B CONTINUES")

    b2 = send_message(
        "call_002",
        "How many days do I have to return it?"
    )

    assert b2["previous_count"] == len(
        b1["messages"]
    )

    assert "14" in b2["answer"] or (
        "fourteen" in b2["answer"].lower()
    )

    print("\nTEST 5 PASSED")


    # --------------------------------------
    # TEST 6: CUSTOMER A CORRECTS ORDER ID
    # --------------------------------------

    print("\nTEST 6: ORDER ID CORRECTION")

    a4 = send_message(
        "call_001",
        "Sorry, I meant order 1003. Check that instead."
    )

    check_order_lookup(a4, "1003")

    print("\nTEST 6 PASSED")


    # --------------------------------------
    # TEST 7: INSPECT THREAD ISOLATION
    # --------------------------------------

    print("\nTEST 7: THREAD ISOLATION")

    history_a = inspect_memory("call_001")

    history_b = inspect_memory("call_002")

    customer_a_messages = [
        message.content
        for message in history_a
        if isinstance(message, HumanMessage)
    ]

    customer_b_messages = [
        message.content
        for message in history_b
        if isinstance(message, HumanMessage)
    ]

    assert customer_a_messages == [
        "Where is my order?",
        "1002",
        "When will it arrive?",
        "Sorry, I meant order 1003. Check that instead."
    ]

    assert customer_b_messages == [
        "What is your return policy?",
        "How many days do I have to return it?"
    ]

    print("\nTEST 7 PASSED")

    print("\n" + "=" * 60)
    print("ALL MEMORY TESTS PASSED")
    print("=" * 60)