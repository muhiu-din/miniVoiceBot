import json
import re
import time
import torch

from typing import Any, Sequence
from uuid import uuid4

from pydantic import PrivateAttr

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


# ==========================================
# 1. CUSTOM AGENTIC QWEN MODEL
# ==========================================

class AgenticQwenModel(LocalQwenChatModel):

    _registry: dict = PrivateAttr(
        default_factory=dict
    )

    @property
    def _llm_type(self) -> str:

        return "agentic-qwen-local"


    # ======================================
    # 2. REGISTER REQUEST-SCOPED TOOLS
    # ======================================

    def register_tools(self, tools):

        registry = {}

        for tool in tools:

            if tool.name in registry:

                raise ValueError(
                    f"Duplicate tool: {tool.name}"
                )

            registry[tool.name] = tool

        self._registry = registry

        return self


    # ======================================
    # 3. BIND TOOLS
    # ======================================

    def bind_tools(
        self,
        tools: Sequence[Any],
        *,
        tool_choice=None,
        **kwargs
    ):

        if tool_choice not in (None, "auto"):

            raise ValueError(
                "Only automatic tool selection is supported."
            )

        schemas = []

        for tool in tools:

            schema = convert_to_openai_tool(tool)

            name = schema["function"]["name"]

            if name not in self._registry:

                raise ValueError(
                    f"Unregistered tool: {name}"
                )

            schemas.append(schema)

        return self.bind(
            tools=schemas,
            **kwargs
        )


    # ======================================
    # 4. PARSE AND VALIDATE MODEL OUTPUT
    # ======================================

    def parse_response(
        self,
        response: str,
        allowed_names: set[str]
    ) -> AIMessage:

        response = response.strip()

        if not response:

            raise ValueError(
                "Empty model response."
            )

        match = re.fullmatch(
            r"<tool_call>\s*(.*?)\s*</tool_call>",
            response,
            flags=re.DOTALL
        )

        # Normal conversational response
        if match is None:

            if (
                "<tool_call" in response
                or "</tool_call" in response
            ):

                raise ValueError(
                    "Malformed tool request."
                )

            return AIMessage(
                content=response
            )

        # Parse JSON tool request
        request = json.loads(
            match.group(1)
        )

        if not isinstance(request, dict):

            raise ValueError(
                "Invalid tool request."
            )

        name = request.get("name")

        args = request.get("arguments")

        # Validate tool name
        if not isinstance(name, str):

            raise ValueError(
                "Invalid tool name."
            )

        if name not in allowed_names:

            raise ValueError(
                "Tool is not enabled."
            )

        if name not in self._registry:

            raise ValueError(
                "Unknown tool."
            )

        # Validate arguments
        if not isinstance(args, dict):

            raise ValueError(
                "Invalid arguments."
            )

        selected_tool = self._registry[name]

        schema = selected_tool.get_input_schema()

        unexpected = set(args) - set(
            schema.model_fields
        )

        if unexpected:

            raise ValueError(
                "Unexpected tool arguments."
            )

        validated = schema.model_validate(
            args,
            strict=True
        ).model_dump()

        for key, value in validated.items():

            if isinstance(value, str):

                if not value.strip():

                    raise ValueError(
                        "Empty tool argument."
                    )

                validated[key] = value.strip()

        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": name,
                    "args": validated,
                    "id": f"call_{uuid4().hex}"
                }
            ]
        )


    # ======================================
    # 5. GENERATE RESPONSE
    # ======================================

    def _generate(
        self,
        messages: list[BaseMessage],
        stop=None,
        run_manager=None,
        **kwargs
    ) -> ChatResult:

        if stop:

            raise NotImplementedError(
                "Custom stop sequences are unsupported."
            )

        # ----------------------------------
        # Retrieve enabled tools
        # ----------------------------------

        tools = kwargs.get("tools", [])

        allowed_names = {
            item["function"]["name"]
            for item in tools
        }

        print("\n" + "=" * 60)
        print("MODEL INVOCATION")

        print("\nAVAILABLE TOOLS:")

        for name in sorted(allowed_names):

            print("-", name)

        print("\nTOTAL TOOLS:", len(tools))

        print("MESSAGE COUNT:", len(messages))


        # ----------------------------------
        # Convert messages for Qwen
        # ----------------------------------

        qwen_messages = convert_messages_for_qwen(
            messages
        )


        # ----------------------------------
        # Determine generation stage
        # ----------------------------------

        has_tool_result = (
            bool(qwen_messages)
            and qwen_messages[-1]["role"] == "tool"
        )


        # ----------------------------------
        # Dynamic token limits
        # ----------------------------------

        generation_limit = (
            80
            if has_tool_result
            else 160
        )

        print("\nGENERATION CONFIGURATION")

        print(
            "Has tool result:",
            has_tool_result
        )

        print(
            "Maximum new tokens:",
            generation_limit
        )


        # ----------------------------------
        # Start performance measurement
        # ----------------------------------

        if torch.cuda.is_available():

            torch.cuda.synchronize()

        inference_start = time.perf_counter()


        # ----------------------------------
        # Execute model inference
        # ----------------------------------

        raw_response = generate_response(
            qwen_messages,
            tools=tools,
            max_new_tokens=generation_limit
        )


        # ----------------------------------
        # Complete performance measurement
        # ----------------------------------

        if torch.cuda.is_available():

            torch.cuda.synchronize()

        inference_elapsed = (
            time.perf_counter() - inference_start
        )

        print("\nINFERENCE PERFORMANCE")

        print(
            f"Inference time: "
            f"{inference_elapsed:.3f} seconds"
        )


        # ----------------------------------
        # GPU memory profiling
        # ----------------------------------

        if torch.cuda.is_available():

            allocated = (
                torch.cuda.memory_allocated()
                / 1024**3
            )

            reserved = (
                torch.cuda.memory_reserved()
                / 1024**3
            )

            free_bytes, total_bytes = (
                torch.cuda.mem_get_info()
            )

            print(
                f"Allocated VRAM: "
                f"{allocated:.2f} GiB"
            )

            print(
                f"Reserved VRAM: "
                f"{reserved:.2f} GiB"
            )

            print(
                f"Free GPU memory: "
                f"{free_bytes / 1024**3:.2f} GiB"
            )

            print(
                f"Total GPU memory: "
                f"{total_bytes / 1024**3:.2f} GiB"
            )


        # ----------------------------------
        # Model response diagnostics
        # ----------------------------------

        print("\nRAW RESPONSE DIAGNOSTICS:")

        print(
            "Contains tool call:",
            "<tool_call>" in raw_response
        )

        print(
            "Contains search query label:",
            "search query:" in raw_response.lower()
        )

        print(
            "Response characters:",
            len(raw_response)
        )


        # ----------------------------------
        # Parse model response
        # ----------------------------------

        ai_message = self.parse_response(
            raw_response,
            allowed_names
        )


        # ----------------------------------
        # Display parsed tool calls
        # ----------------------------------

        print("\nPARSED TOOL CALLS:")

        if ai_message.tool_calls:

            for call in ai_message.tool_calls:

                print(
                    "Tool:",
                    call["name"]
                )

                print(
                    "Argument fields:",
                    list(call["args"].keys())
                )

                print(
                    "Tool call ID:",
                    call["id"]
                )

        else:

            print("No tool requested.")

        print("=" * 60)


        # ----------------------------------
        # Return LangChain response
        # ----------------------------------

        return ChatResult(
            generations=[
                ChatGeneration(
                    message=ai_message
                )
            ]
        )