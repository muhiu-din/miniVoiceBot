
import json
import re
from uuid import uuid4
import time

import torch

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    BitsAndBytesConfig
)

from langchain_core.messages import AIMessage

from langchain_core.utils.function_calling import (
    convert_to_openai_tool
)

from lesson_01_tools import get_order_status


# ==========================================
# 1. MODEL CONFIGURATION
# ==========================================

MODEL_ID = "Qwen/Qwen3-4B-Instruct-2507"

if not torch.cuda.is_available():
    raise RuntimeError("CUDA GPU is required for this experiment.")

COMPUTE_DTYPE = (
    torch.bfloat16
    if torch.cuda.is_bf16_supported()
    else torch.float16
)

quantization_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=COMPUTE_DTYPE,
    bnb_4bit_use_double_quant=True
)


# ==========================================
# 2. LOAD TOKENIZER AND MODEL
# ==========================================

print("Loading tokenizer...")

tokenizer = AutoTokenizer.from_pretrained(
    MODEL_ID,
    local_files_only=True
)

print("Loading Qwen model...")

model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    quantization_config=quantization_config,
    device_map={"": 0},
    dtype=COMPUTE_DTYPE,
    attn_implementation="sdpa",
    use_kernels=False,
    local_files_only=True
)

model.eval()

print("Model loaded successfully.")


# ==========================================
# 3. REGISTER AVAILABLE TOOLS
# ==========================================

available_tools = {
    get_order_status.name: get_order_status
}

tool_schemas = [
    convert_to_openai_tool(tool)
    for tool in available_tools.values()
]

print("\nAVAILABLE TOOL SCHEMAS")

print(
    json.dumps(
        tool_schemas,
        indent=4
    )
)


# ==========================================
# 4. SYSTEM PROMPT
# ==========================================

SYSTEM_PROMPT = """
You are a professional customer service representative.

Use the available tool to check order status.

When a customer asks about an order and provides an
order ID, request the get_order_status tool.

If the customer has not provided an order ID,
ask them to provide it.

Never invent an order ID, order status, or delivery date.

For greetings and general conversation, respond normally
without calling tools.

When requesting a tool, output only the tool call.
"""


# ==========================================
# 5. OPTIMIZED MODEL RESPONSE GENERATION
# ==========================================

def generate_response(
    messages: list,
    tools=None,
    max_new_tokens: int = 192
) -> str:

    # --------------------------------------
    # 1. SELECT AVAILABLE TOOLS
    # --------------------------------------

    active_tools = (
        tool_schemas
        if tools is None
        else tools
    )

    # --------------------------------------
    # 2. FORMAT CHAT TEMPLATE
    # --------------------------------------

    formatted_prompt = tokenizer.apply_chat_template(
        messages,
        tools=active_tools,
        tokenize=False,
        add_generation_prompt=True
    )

    # --------------------------------------
    # 3. TOKENIZATION
    # --------------------------------------

    inputs = tokenizer(
        formatted_prompt,
        return_tensors="pt",
        add_special_tokens=False
    )

    input_device = (
        model.get_input_embeddings()
        .weight.device
    )

    inputs = inputs.to(input_device)

    input_length = inputs["input_ids"].shape[1]

    # --------------------------------------
    # 4. PERFORMANCE MEASUREMENT
    # --------------------------------------

    if torch.cuda.is_available():

        torch.cuda.synchronize()

    start_time = time.perf_counter()

    # --------------------------------------
    # 5. MODEL GENERATION
    # --------------------------------------

    with torch.inference_mode():

        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            use_cache=True,
            pad_token_id=(
                tokenizer.pad_token_id
                if tokenizer.pad_token_id is not None
                else tokenizer.eos_token_id
            )
        )

    if torch.cuda.is_available():

        torch.cuda.synchronize()

    elapsed = (
        time.perf_counter() - start_time
    )

    # --------------------------------------
    # 6. EXTRACT GENERATED TOKENS
    # --------------------------------------

    generated_ids = (
        output_ids[0][input_length:].tolist()
    )

    raw_output_length = len(generated_ids)

    eos_ids = (
        model.generation_config.eos_token_id
    )

    if isinstance(eos_ids, int):

        eos_ids = [eos_ids]

    stop_ids = set(eos_ids or [])

    if tokenizer.eos_token_id is not None:

        stop_ids.add(tokenizer.eos_token_id)

    if tokenizer.pad_token_id is not None:

        stop_ids.add(tokenizer.pad_token_id)

    reached_eos = bool(
        generated_ids
        and generated_ids[-1] in stop_ids
    )

    while (
        generated_ids
        and generated_ids[-1] in stop_ids
    ):

        generated_ids.pop()

    output_length = len(generated_ids)

    # --------------------------------------
    # 7. CALCULATE GENERATION THROUGHPUT
    # --------------------------------------

    tokens_per_second = (
        output_length / elapsed
        if elapsed > 0
        else 0
    )

    print("\nTOKEN PERFORMANCE")

    print("Input tokens:", input_length)

    print("Generated tokens:", output_length)

    print("Token limit:", max_new_tokens)

    print(
        f"Generation time: "
        f"{elapsed:.3f} seconds"
    )

    print(
        f"Effective tokens/second: "
        f"{tokens_per_second:.2f}"
    )

    print("Reached EOS:", reached_eos)

    if (
        raw_output_length >= max_new_tokens
        and not reached_eos
    ):

        print(
            "WARNING: Generation reached token limit."
        )

    # --------------------------------------
    # 8. DECODE RESPONSE
    # --------------------------------------

    response = tokenizer.decode(
        generated_ids,
        skip_special_tokens=False
    ).strip()

    return response
# ==========================================
# 6. PARSE MODEL TOOL REQUEST
# ==========================================

def parse_model_response(response: str) -> AIMessage:

    match = re.fullmatch(
        r"<tool_call>\s*(.*?)\s*</tool_call>",
        response,
        flags=re.DOTALL
    )

    # A normal response has no tool request.
    if match is None:

        if "<tool_call" in response or "</tool_call" in response:
            raise ValueError("Malformed or multiple tool calls.")

        return AIMessage(content=response)

    # Extract the JSON string.
    raw_json = match.group(1)

    # Convert JSON into a Python dictionary.
    tool_request = json.loads(raw_json)

    if not isinstance(tool_request, dict):
        raise ValueError("Tool request must be a JSON object.")

    tool_name = tool_request.get("name")
    tool_args = tool_request.get("arguments")

    if not isinstance(tool_name, str):
        raise ValueError("Invalid tool name.")

    # Validate that the tool exists.
    if tool_name not in available_tools:
        raise ValueError(f"Unknown tool: {tool_name}")

    # Validate that arguments are a dictionary.
    if not isinstance(tool_args, dict):
        raise ValueError("Tool arguments must be a dictionary.")

    # Reject missing or unexpected arguments.
    if set(tool_args) != {"order_id"}:
        raise ValueError("Expected only the order_id argument.")

    # Validate arguments using the tool's input schema.
    selected_tool = available_tools[tool_name]

    validated_args = (
        selected_tool
        .get_input_schema()
        .model_validate(tool_args, strict=True)
        .model_dump()
    )

    if not validated_args["order_id"].strip():
        raise ValueError("Order ID cannot be empty.")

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
# 7. TEST THE MODEL
# ==========================================

def run_test(customer_question: str):

    print("\n" + "=" * 60)

    print("CUSTOMER:")
    print(customer_question)

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },
        {
            "role": "user",
            "content": customer_question
        }
    ]

    raw_response = generate_response(messages)

    print("\nRAW MODEL RESPONSE:")
    print(raw_response)

    try:

        ai_message = parse_model_response(raw_response)

        if ai_message.tool_calls:

            print("\nMODEL DECISION: TOOL CALL")

            print(
                json.dumps(
                    ai_message.tool_calls,
                    indent=4
                )
            )

        else:

            print("\nMODEL DECISION: NORMAL RESPONSE")
            print(ai_message.content)

    except ValueError as error:

        print("\nINVALID TOOL REQUEST:")
        print(error)


# ==========================================
# 8. MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    test_questions = [
        "Where is my order 1002?",
        "Where is my order?",
        "Hello, how are you?",
        "Please check the status of order 9999."
    ]

    for question in test_questions:

        run_test(question)
