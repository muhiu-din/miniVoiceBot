
import json

from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
    AIMessage,
    ToolMessage
)

from lesson_03_real_tool_calling import (
    available_tools,
    generate_response,
    parse_model_response
)


# ==========================================
# 1. AGENT CONFIGURATION
# ==========================================

MAX_TOOL_CALLS = 3

SYSTEM_PROMPT = """
You are a professional customer service representative.

You have access to tools that can retrieve order information.

Follow these rules:

1. If a customer asks about an order and provides an order ID,
   request the get_order_status tool.

2. If an order ID is missing, ask the customer to provide it.

3. If a tool result is already available for the current
   question, use that result to answer the customer.

4. Never request the same lookup repeatedly when its
   result is already available.

5. Never invent order information.

6. If the tool reports that the order was not found,
   explain this and ask the customer to verify their ID.

7. For greetings and general conversation, respond normally.

8. When requesting a tool, output only the tool call.

9. Keep customer-facing responses concise and professional.
"""


# ==========================================
# 2. CONVERT LANGCHAIN MESSAGES TO QWEN
# ==========================================

def convert_messages_for_qwen(messages: list) -> list:

    formatted_messages = []

    for message in messages:

        if isinstance(message, SystemMessage):

            formatted_messages.append({
                "role": "system",
                "content": message.content
            })

        elif isinstance(message, HumanMessage):

            formatted_messages.append({
                "role": "user",
                "content": message.content
            })

        elif isinstance(message, AIMessage):

            formatted_message = {
                "role": "assistant",
                "content": message.content
            }

            if message.tool_calls:

                formatted_message["tool_calls"] = [
                    {
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": call["args"]
                        }
                    }
                    for call in message.tool_calls
                ]

            formatted_messages.append(formatted_message)

        elif isinstance(message, ToolMessage):

            formatted_messages.append({
                "role": "tool",
                "name": message.name,
                "content": message.content,
                "tool_call_id": message.tool_call_id
            })

        else:

            raise TypeError(
                f"Unsupported message type: {type(message).__name__}"
            )

    return formatted_messages


# ==========================================
# 3. SAFE FALLBACK RESPONSE
# ==========================================

def finish_with_fallback(messages: list, reason: str):

    print("\nAGENT STOPPED:")
    print(reason)

    response = (
        "I'm sorry, I couldn't complete your request. "
        "Please try again."
    )

    messages.append(
        AIMessage(content=response)
    )

    return response, messages


# ==========================================
# 4. AUTONOMOUS AGENT LOOP
# ==========================================

def run_agent(customer_question: str):

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=customer_question)
    ]

    executed_calls = set()

    print("\n" + "=" * 60)

    print("CUSTOMER:")
    print(customer_question)

    for iteration in range(MAX_TOOL_CALLS + 1):

        print(f"\nAGENT ITERATION: {iteration + 1}")

        # ----------------------------------
        # A. Prepare conversation for Qwen
        # ----------------------------------

        qwen_messages = convert_messages_for_qwen(messages)

        # ----------------------------------
        # B. Generate actual LLM response
        # ----------------------------------

        raw_response = generate_response(qwen_messages)

        print("\nRAW MODEL RESPONSE:")
        print(raw_response)

        # ----------------------------------
        # C. Parse and validate response
        # ----------------------------------

        try:

            ai_message = parse_model_response(raw_response)

        except ValueError as error:

            return finish_with_fallback(
                messages,
                str(error)
            )

        # ----------------------------------
        # D. Check whether agent has finished
        # ----------------------------------

        if not ai_message.tool_calls:

            if not ai_message.content.strip():

                return finish_with_fallback(
                    messages,
                    "Model generated an empty response."
                )

            messages.append(ai_message)

            return ai_message.content, messages

        # ----------------------------------
        # E. Prevent excessive tool calls
        # ----------------------------------

        if iteration >= MAX_TOOL_CALLS:

            return finish_with_fallback(
                messages,
                "Maximum tool calls reached."
            )

        # Lesson 3 supports one tool call
        # per model response.

        tool_call = ai_message.tool_calls[0]

        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        tool_id = tool_call["id"]

        # ----------------------------------
        # F. Prevent duplicate executions
        # ----------------------------------

        call_signature = (
            tool_name,
            json.dumps(tool_args, sort_keys=True)
        )

        if call_signature in executed_calls:

            return finish_with_fallback(
                messages,
                "Repeated tool request detected."
            )

        executed_calls.add(call_signature)

        messages.append(ai_message)

        # ----------------------------------
        # G. Execute requested tool
        # ----------------------------------

        print("\nEXECUTING TOOL:")
        print(tool_name)

        print("ARGUMENTS:")
        print(json.dumps(tool_args, indent=4))

        selected_tool = available_tools[tool_name]

        try:

            tool_result = selected_tool.invoke(tool_args)

        except Exception as error:

            print("TOOL ERROR:", type(error).__name__)

            tool_result = {
                "success": False,
                "message": "Tool execution failed."
            }

        print("\nTOOL RESULT:")
        print(json.dumps(tool_result, indent=4))

        # ----------------------------------
        # H. Add tool result to conversation
        # ----------------------------------

        tool_message = ToolMessage(
            content=json.dumps(
                tool_result,
                ensure_ascii=False
            ),
            tool_call_id=tool_id,
            name=tool_name
        )

        messages.append(tool_message)

    return finish_with_fallback(
        messages,
        "Agent execution limit reached."
    )


# ==========================================
# 5. DISPLAY CONVERSATION HISTORY
# ==========================================

def display_history(messages: list):

    print("\nCOMPLETE MESSAGE HISTORY")

    for index, message in enumerate(messages, start=1):

        print("\n" + "-" * 50)

        print(f"Message: {index}")
        print(f"Type: {type(message).__name__}")
        print(f"Content: {message.content}")

        if isinstance(message, AIMessage) and message.tool_calls:

            print("Tool Calls:")

            print(
                json.dumps(
                    message.tool_calls,
                    indent=4
                )
            )

        if isinstance(message, ToolMessage):

            print("Tool Call ID:", message.tool_call_id)


# ==========================================
# 6. MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    questions = [
        "Where is my order 1002?",
        "Where is my order?",
        "Hello, how are you?",
        "Please check the status of order 9999."
    ]

    for question in questions:

        final_answer, history = run_agent(question)

        print("\nFINAL CSR RESPONSE:")
        print(final_answer)

        tool_count = sum(
            isinstance(message, ToolMessage)
            for message in history
        )

        print("\nTOTAL TOOL EXECUTIONS:", tool_count)

        display_history(history)
