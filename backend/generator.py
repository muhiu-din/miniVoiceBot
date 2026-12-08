import torch
import soundfile as sf

from transformers import (
    Qwen2_5OmniForConditionalGeneration,
    Qwen2_5OmniProcessor,
    BitsAndBytesConfig
)

MODEL_ID = "Qwen/Qwen2.5-Omni-3B"

quantization_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True,
    llm_int8_skip_modules=["token2wav"]
)

processor = Qwen2_5OmniProcessor.from_pretrained(
    MODEL_ID
)

model = Qwen2_5OmniForConditionalGeneration.from_pretrained(
    MODEL_ID,
    quantization_config=quantization_config,
    device_map="auto",
    torch_dtype=torch.bfloat16,
    enable_audio_output=True,
    attn_implementation="sdpa"
)

model.eval()


def generate_response(user_text):

    conversation = [
        {
            "role": "system",
            "content": [
                {
                    "type": "text",
                    "text": "You are Qwen, a virtual human developed by the Qwen Team, Alibaba Group, capable of perceiving auditory and visual inputs, as well as generating text and speech."
                }
            ]
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": user_text
                }
            ]
        }
    ]

    inputs = processor.apply_chat_template(
        conversation,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt"
    ).to(model.thinker.device)

    with torch.inference_mode():

        text_ids, audio = model.generate(
            **inputs,
            return_audio=True,
            thinker_max_new_tokens=64,
            talker_max_new_tokens=512
        )

    new_tokens = text_ids[
        :, inputs["input_ids"].shape[1]:
    ]

    response = processor.batch_decode(
        new_tokens,
        skip_special_tokens=True
    )[0]

    waveform = audio.reshape(-1).detach().float().cpu().numpy()

    output_path = "audio/output.wav"

    sf.write(
        output_path,
        waveform,
        samplerate=24000
    )

    return response, output_path


if __name__ == "__main__":

    response, audio_path = generate_response(
        "Introduce yourself in one short sentence."
    )

    print("AI:", response)
    print("Audio saved:", audio_path)