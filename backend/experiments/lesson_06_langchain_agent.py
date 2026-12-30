import json
import time

from langchain.agents import create_agent

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    ToolMessage
)

from langgraph.errors import GraphRecursionError

from lesson_01_tools import get_order_status

from lesson_04_agent_loop import SYSTEM_PROMPT

from lesson_05_qwen_adapter import LocalQwenChatModel


# ==========================================
# 1. INITIALIZE OUR CUSTOM MODEL
# ==========================================

print("\nInitializing local Qwen adapter...")

model = LocalQwenChatModel()


# ==========================================
# 2. REGISTER TOOLS
# ==========================================

tools = [
    get_order_status
]


# ==========================================
# 3. CREATE LANGCHAIN AGENT
# ==========================================

print("Creating LangChain agent...")

agent = create_agent(
    model=model,
    tools=tools,
    system_prompt=SYSTEM_PROMPT
)

print("LangChain agent created successfully.")


# ==========================================
# 4. DISPLAY AGENT MESSAGE HISTORY
# ==========================================

def display_history(messages):

    print("\nAGENT EXECUTION HISTORY")

    for index, message in enumerate(messages, start=1):

        print("\n" + "-" * 50)

        print(f"Message Number: {index}")
        print(f"Message Type: {type(message).__name__}")

        if message.content:

            print("Content:")
            print(message.content)

        if isinstance(message, AIMessage):

            if message.tool_calls:

                print("Requested Tools:")

                print(
                    json.dumps(
                        message.tool_calls,
                        indent=4
                    )
                )

        if isinstance(message, ToolMessage):

            print("Executed Tool:", message.name)
            print("Tool Call ID:", message.tool_call_id)


# ==========================================
# 5. RUN THE AGENT
# ==========================================

def run_agent(customer_question: str):

    print("\n" + "=" * 60)
    print("CUSTOMER:")
    print(customer_question)

    start_time = time.perf_counter()

    result = agent.invoke(
        {
            "messages": [
                HumanMessage(
                    content=customer_question
                )
            ]
        },
        config={
            "recursion_limit": 10
        }
    )

    end_time = time.perf_counter()

    messages = result["messages"]

    final_message = messages[-1]

    if not isinstance(final_message, AIMessage):
        raise ValueError("Agent did not return an AI response.")

    if final_message.tool_calls:
        raise ValueError("Agent stopped with pending tool calls.")

    if not final_message.content.strip():
        raise ValueError("Agent returned an empty answer.")

    final_answer = final_message.content

    # Count model responses
    llm_calls = sum(
        isinstance(message, AIMessage)
        for message in messages
    )

    # Count completed tool messages
    tool_messages = [
        message
        for message in messages
        if isinstance(message, ToolMessage)
    ]

    tool_count = len(tool_messages)

    execution_time = end_time - start_time

    print("\nFINAL CSR RESPONSE:")
    print(final_answer)

    print("\nEXECUTION METRICS")

    print("LLM responses:", llm_calls)
    print("Tool results:", tool_count)
    print("Total messages:", len(messages))

    print(
        f"Execution time: {execution_time:.2f} seconds"
    )

    display_history(messages)

    return {
        "question": customer_question,
        "answer": final_answer,
        "messages": messages,
        "llm_calls": llm_calls,
        "tool_count": tool_count,
        "execution_time": execution_time
    }


# ==========================================
# 6. VALIDATE AGENT BEHAVIOR
# ==========================================

def validate_result(
    result: dict,
    expected_order_id=None,
    expected_success=None
):

    messages = result["messages"]

    tool_messages = [
        message
        for message in messages
        if isinstance(message, ToolMessage)
    ]

    tool_requests = [
        call
        for message in messages
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    ]

    # Cases where no tool should be used
    if expected_order_id is None:

        assert len(tool_messages) == 0
        assert len(tool_requests) == 0
        assert result["llm_calls"] == 1

        return

    # Cases where a lookup should happen
    assert len(tool_requests) == 1
    assert len(tool_messages) == 1

    request = tool_requests[0]
    response = tool_messages[0]

    assert request["name"] == "get_order_status"

    assert request["args"] == {
        "order_id": expected_order_id
    }

    assert response.name == "get_order_status"

    assert response.tool_call_id == request["id"]

    assert response.status == "success"

    tool_data = json.loads(response.content)

    assert tool_data["success"] == expected_success

    if expected_success:

        assert tool_data["order_id"] == expected_order_id

    assert result["llm_calls"] == 2


# ==========================================
# 7. AUTOMATED TEST CASES
# ==========================================

test_cases = [
    {
        "question": "Where is my order 1002?",
        "order_id": "1002",
        "success": True
    },
    {
        "question": "Where is my order?",
        "order_id": None,
        "success": None
    },
    {
        "question": "Hello, how are you?",
        "order_id": None,
        "success": None
    },
    {
        "question": "Check order 9999.",
        "order_id": "9999",
        "success": False
    },
    {
        "question": "Has order 1003 been delivered?",
        "order_id": "1003",
        "success": True
    },
    {
        "question": "Mera order 1001 kahan hai?",
        "order_id": "1001",
        "success": True
    }
]


# ==========================================
# 8. MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    passed = 0
    failed = 0

    successful_results = []

    for index, test in enumerate(test_cases, start=1):

        print(f"\nRUNNING TEST {index}")

        try:

            result = run_agent(
                test["question"]
            )

            validate_result(
                result,
                expected_order_id=test["order_id"],
                expected_success=test["success"]
            )

            successful_results.append(result)

            passed += 1

            print(f"\nTEST {index} PASSED")

        except GraphRecursionError:

            failed += 1

            print(f"\nTEST {index} FAILED")
            print("Agent execution limit reached.")

        except AssertionError as error:

            failed += 1

            print(f"\nTEST {index} FAILED")
            print("Unexpected agent behavior.", error)

        except Exception as error:

            failed += 1

            print(f"\nTEST {index} FAILED")
            print(type(error).__name__)
            print(error)

    # Display summary

    print("\n" + "=" * 60)
    print("FINAL TEST SUMMARY")
    print("=" * 60)

    print("Total tests:", len(test_cases))
    print("Passed:", passed)
    print("Failed:", failed)

    pass_rate = passed / len(test_cases) * 100

    print(f"Pass rate: {pass_rate:.2f}%")

    if successful_results:

        average_time = sum(
            result["execution_time"]
            for result in successful_results
        ) / len(successful_results)

        print(
            f"Average successful execution time: "
            f"{average_time:.2f} seconds"
        )