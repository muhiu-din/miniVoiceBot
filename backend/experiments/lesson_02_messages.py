import json

from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
    AIMessage,
    ToolMessage
)

from lesson_01_tools import get_order_status


# ------------------------------------
# 1. Register available tools
# ------------------------------------

available_tools = {
    get_order_status.name: get_order_status
}


# ------------------------------------
# 2. Initialize conversation history
# ------------------------------------

messages = []


# ------------------------------------
# 3. System instructions
# ------------------------------------

system_message = SystemMessage(
    content=(
        "You are a professional customer service agent. "
        "Use available tools to retrieve order information. "
        "Never invent order details."
    )
)

messages.append(system_message)


# ------------------------------------
# 4. Customer message
# ------------------------------------

human_message = HumanMessage(
    content="Where is my order 1002?"
)

messages.append(human_message)

print("\nCUSTOMER:")
print(human_message.content)


# ------------------------------------
# 5. Simulated LLM tool request
# ------------------------------------

ai_message = AIMessage(
    content="",
    tool_calls=[
        {
            "name": "get_order_status",
            "args": {
                "order_id": "1002"
            },
            "id": "call_001"
        }
    ]
)

messages.append(ai_message)

print("\nAI TOOL REQUEST:")
print(json.dumps(ai_message.tool_calls, indent=4))


# ------------------------------------
# 6. Process requested tools
# ------------------------------------

for tool_call in ai_message.tool_calls:

    tool_name = tool_call["name"]
    tool_args = tool_call["args"]
    tool_id = tool_call["id"]

    print("\nTOOL NAME:", tool_name)
    print("TOOL ARGUMENTS:", tool_args)
    print("TOOL ID:", tool_id)

    selected_tool = available_tools.get(tool_name)

    if selected_tool is None:

        result = {
            "success": False,
            "message": "Unknown tool"
        }

    else:

        result = selected_tool.invoke(tool_args)

    print("\nTOOL EXECUTION RESULT:")
    print(json.dumps(result, indent=4))


    # --------------------------------
    # 7. Return result to conversation
    # --------------------------------

    tool_message = ToolMessage(
        content=json.dumps(result),
        tool_call_id=tool_id,
        name=tool_name
    )

    messages.append(tool_message)


# ------------------------------------
# 8. Simulated final AI response
# ------------------------------------

final_response = AIMessage(
    content=(
        "Your order 1002 has been dispatched "
        "and is expected to arrive tomorrow."
    )
)

messages.append(final_response)

print("\nFINAL AI RESPONSE:")
print(final_response.content)


# ------------------------------------
# 9. Display conversation history
# ------------------------------------

print("\nCOMPLETE CONVERSATION HISTORY")

for index, message in enumerate(messages, start=1):

    print("\n" + "=" * 50)
    print(f"Message Number: {index}")
    print(f"Message Type: {type(message).__name__}")
    print(f"Content: {message.content}")

    if isinstance(message, AIMessage) and message.tool_calls:

        print("Tool Calls:")
        print(json.dumps(message.tool_calls, indent=4))

    if isinstance(message, ToolMessage):

        print(f"Tool Call ID: {message.tool_call_id}")