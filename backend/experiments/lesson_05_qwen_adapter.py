import json

from typing import Any, Optional, Sequence

from langchain_core.language_models.chat_models import (
    BaseChatModel
)

from langchain_core.messages import (
    BaseMessage,
    HumanMessage,
    SystemMessage
)

from langchain_core.outputs import (
    ChatResult,
    ChatGeneration
)

from langchain_core.callbacks import (
    CallbackManagerForLLMRun
)

from langchain_core.utils.function_calling import (
    convert_to_openai_tool
)

from lesson_01_tools import get_order_status

from lesson_03_real_tool_calling import (
    generate_response,
    parse_model_response,
    available_tools
)

from lesson_04_agent_loop import (
    convert_messages_for_qwen,
    SYSTEM_PROMPT
)


# ==========================================
# 1. CUSTOM LANGCHAIN CHAT MODEL
# ==========================================

class LocalQwenChatModel(BaseChatModel):

    model_name: str = "Qwen/Qwen3-4B-Instruct-2507"

    # --------------------------------------
    # 2. MODEL IDENTIFIER
    # --------------------------------------

    @property
    def _llm_type(self) -> str:

        return "local-qwen-transformers"

    # --------------------------------------
    # 3. MODEL INFORMATION
    # --------------------------------------

    @property
    def _identifying_params(self) -> dict:

        return {
            "model_name": self.model_name,
            "quantization": "4bit-nf4"
        }

    # --------------------------------------
    # 4. BIND TOOLS
    # --------------------------------------

    def bind_tools(
        self,
        tools: Sequence[Any],
        *,
        tool_choice=None,
        **kwargs: Any
    ):

        if tool_choice not in (None, "auto"):

            raise ValueError(
                "Only automatic tool selection is supported."
            )

        formatted_tools = []

        for tool in tools:

            schema = convert_to_openai_tool(tool)

            tool_name = schema["function"]["name"]

            if tool_name not in available_tools:

                raise ValueError(
                    f"Unsupported tool: {tool_name}"
                )

            formatted_tools.append(schema)

        return self.bind(
            tools=formatted_tools,
            **kwargs
        )

    # --------------------------------------
    # 5. ACTUAL MODEL INFERENCE
    # --------------------------------------

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Optional[
            CallbackManagerForLLMRun
        ] = None,
        **kwargs: Any
    ) -> ChatResult:

        if stop:

            raise NotImplementedError(
                "Custom stop sequences are not supported yet."
            )

        # Retrieve tools supplied by bind_tools()
        tools = kwargs.get("tools", [])

        print("\nADAPTER: Number of tools:", len(tools))

        # Convert LangChain messages into
        # Qwen-compatible dictionaries.
        qwen_messages = convert_messages_for_qwen(
            messages
        )

        # Run our existing local Qwen model.
        raw_response = generate_response(
            qwen_messages,
            tools=tools
        )

        print("\nRAW QWEN RESPONSE:")
        print(raw_response)

        # Convert raw text into AIMessage.
        ai_message = parse_model_response(
            raw_response
        )

        # Collect names of tools that are
        # actually enabled for this invocation.
        allowed_names = {
            tool["function"]["name"]
            for tool in tools
        }

        # Reject requests for disabled tools.
        for call in ai_message.tool_calls:

            if call["name"] not in allowed_names:

                raise ValueError(
                    f"Tool is not enabled: {call['name']}"
                )

        if (
            not ai_message.tool_calls
            and not ai_message.content.strip()
        ):

            raise ValueError(
                "Model generated an empty response."
            )

        # Package the AIMessage for LangChain.
        generation = ChatGeneration(
            message=ai_message
        )

        return ChatResult(
            generations=[generation]
        )


# ==========================================
# 6. TEST WITHOUT TOOLS
# ==========================================

def test_normal_invocation(model):

    print("\n" + "=" * 60)
    print("TEST 1: MODEL WITHOUT TOOLS")

    messages = [
        SystemMessage(
            content="You are a helpful assistant."
        ),
        HumanMessage(
            content="Hello, how are you?"
        )
    ]

    response = model.invoke(messages)

    print("\nRESPONSE TYPE:")
    print(type(response).__name__)

    print("\nCONTENT:")
    print(response.content)

    print("\nTOOL CALLS:")
    print(response.tool_calls)

    assert not response.tool_calls
    assert response.content.strip()

    print("\nTEST 1 PASSED")


# ==========================================
# 7. TEST WITH TOOLS
# ==========================================

def test_tool_invocation(model):

    print("\n" + "=" * 60)
    print("TEST 2: MODEL WITH TOOLS")

    model_with_tools = model.bind_tools(
        [get_order_status]
    )

    messages = [
        SystemMessage(
            content=SYSTEM_PROMPT
        ),
        HumanMessage(
            content="Where is my order 1002?"
        )
    ]

    response = model_with_tools.invoke(messages)

    print("\nRESPONSE TYPE:")
    print(type(response).__name__)

    print("\nCONTENT:")
    print(response.content)

    print("\nTOOL CALLS:")

    print(
        json.dumps(
            response.tool_calls,
            indent=4
        )
    )

    assert len(response.tool_calls) == 1

    tool_call = response.tool_calls[0]

    assert tool_call["name"] == "get_order_status"

    assert tool_call["args"] == {
        "order_id": "1002"
    }

    print("\nTEST 2 PASSED")


# ==========================================
# 8. TEST MISSING INFORMATION
# ==========================================

def test_missing_order_id(model):

    print("\n" + "=" * 60)
    print("TEST 3: MISSING ORDER ID")

    model_with_tools = model.bind_tools(
        [get_order_status]
    )

    messages = [
        SystemMessage(
            content=SYSTEM_PROMPT
        ),
        HumanMessage(
            content="Where is my order?"
        )
    ]

    response = model_with_tools.invoke(messages)

    print("\nCONTENT:")
    print(response.content)

    print("\nTOOL CALLS:")
    print(response.tool_calls)

    assert not response.tool_calls
    assert response.content.strip()

    print("\nTEST 3 PASSED")


# ==========================================
# 9. VERIFY BINDING DOES NOT CHANGE
#    THE ORIGINAL MODEL
# ==========================================

def test_unbound_model(model):

    print("\n" + "=" * 60)
    print("TEST 4: ORIGINAL MODEL WITHOUT TOOLS")

    messages = [
        SystemMessage(
            content=(
                "You have no order lookup tools. "
                "Do not invent order information."
            )
        ),
        HumanMessage(
            content="Check order 1002."
        )
    ]

    response = model.invoke(messages)

    print("\nCONTENT:")
    print(response.content)

    print("\nTOOL CALLS:")
    print(response.tool_calls)

    assert not response.tool_calls
    assert response.content.strip()

    print("\nTEST 4 PASSED")


# ==========================================
# 10. MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    print("\nINITIALIZING LANGCHAIN ADAPTER")

    model = LocalQwenChatModel()

    print("\nMODEL TYPE:")
    print(model._llm_type)

    print("\nMODEL INFORMATION:")
    print(model._identifying_params)

    test_normal_invocation(model)

    test_tool_invocation(model)

    test_missing_order_id(model)

    test_unbound_model(model)

    print("\n" + "=" * 60)
    print("ALL FOUR ADAPTER TESTS PASSED")