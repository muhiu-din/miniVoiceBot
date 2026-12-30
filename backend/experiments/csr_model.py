import json
import re

from uuid import uuid4
from typing import Any, Sequence

from langchain_core.messages import (
    AIMessage,
    BaseMessage
)

from langchain_core.outputs import (
    ChatGeneration,
    ChatResult
)

from langchain_core.utils.function_calling import (
    convert_to_openai_tool
)

from lesson_03_real_tool_calling import (
    generate_response
)

from lesson_04_agent_loop import (
    convert_messages_for_qwen
)

from lesson_05_qwen_adapter import (
    LocalQwenChatModel
)

from csr_tools import TOOL_REGISTRY


# ==========================================
# 1. GENERALIZED TOOL PARSER
# ==========================================

def parse_csr_response(
    response: str,
    allowed_names: set[str]
) -> AIMessage:

    response = response.strip()

    if not response:

        raise ValueError("Empty model response.")

    match = re.fullmatch(
        r"<tool_call>\s*(.*?)\s*</tool_call>",
        response,
        flags=re.DOTALL
    )

    # Normal conversation
    if match is None:

        if (
            "<tool_call" in response
            or "</tool_call" in response
        ):

            raise ValueError(
                "Malformed or multiple tool calls."
            )

        return AIMessage(content=response)

    # Extract tool request
    request = json.loads(match.group(1))

    if not isinstance(request, dict):

        raise ValueError(
            "Tool request must be an object."
        )

    tool_name = request.get("name")

    tool_args = request.get("arguments")

    # Validate tool name
    if not isinstance(tool_name, str):

        raise ValueError("Invalid tool name.")

    if tool_name not in TOOL_REGISTRY:

        raise ValueError(
            f"Unknown tool: {tool_name}"
        )

    if tool_name not in allowed_names:

        raise ValueError(
            f"Tool is disabled: {tool_name}"
        )

    if not isinstance(tool_args, dict):

        raise ValueError(
            "Tool arguments must be a dictionary."
        )

    # Retrieve the requested tool
    selected_tool = TOOL_REGISTRY[tool_name]

    # Dynamically retrieve its schema
    schema = selected_tool.get_input_schema()

    # Reject unexpected argument names
    allowed_fields = set(schema.model_fields)

    unexpected_fields = set(tool_args) - allowed_fields

    if unexpected_fields:

        raise ValueError(
            f"Unexpected arguments: {unexpected_fields}"
        )

    # Validate required arguments and data types
    validated_args = schema.model_validate(
        tool_args,
        strict=True
    ).model_dump()

    # Reject empty string arguments
    for key, value in validated_args.items():

        if isinstance(value, str):

            if not value.strip():

                raise ValueError(
                    f"{key} cannot be empty."
                )

            validated_args[key] = value.strip()

    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": tool_name,
                "args": validated_args,
                "id": f"call_{uuid4().hex}"
            }
        ]
    )


# ==========================================
# 2. MULTI-TOOL QWEN ADAPTER
# ==========================================

class CSRQwenChatModel(LocalQwenChatModel):

    @property
    def _llm_type(self) -> str:

        return "csr-local-qwen"


    # ======================================
    # 3. DYNAMIC TOOL BINDING
    # ======================================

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

            if tool_name not in TOOL_REGISTRY:

                raise ValueError(
                    f"Unsupported tool: {tool_name}"
                )

            formatted_tools.append(schema)

        return self.bind(
            tools=formatted_tools,
            **kwargs
        )


    # ======================================
    # 4. MODEL INFERENCE
    # ======================================

    def _generate(
        self,
        messages: list[BaseMessage],
        stop=None,
        run_manager=None,
        **kwargs: Any
    ) -> ChatResult:

        if stop:

            raise NotImplementedError(
                "Custom stop sequences are not supported."
            )

        tools = kwargs.get("tools", [])

        allowed_names = {
            tool["function"]["name"]
            for tool in tools
        }

        print("\nENABLED TOOLS:")
        print(sorted(allowed_names))

        qwen_messages = convert_messages_for_qwen(
            messages
        )

        raw_response = generate_response(
            qwen_messages,
            tools=tools
        )

        print("\nRAW MODEL RESPONSE:")
        print(raw_response)

        ai_message = parse_csr_response(
            raw_response,
            allowed_names
        )

        return ChatResult(
            generations=[
                ChatGeneration(
                    message=ai_message
                )
            ]
        )