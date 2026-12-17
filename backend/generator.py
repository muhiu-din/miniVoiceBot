import torch
from threading import Event
import soundfile as sf

from transformers import (
    Qwen2_5OmniForConditionalGeneration,
    Qwen2_5OmniProcessor,
    BitsAndBytesConfig,
    StoppingCriteriaList
)
from cancellation import (
    InterruptCriteria,
    GenerationCancelled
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


def generate_response(
    conversation,
    cancel_event=None
):

    if cancel_event is None:
        cancel_event = Event()

    if cancel_event.is_set():
        raise GenerationCancelled()

    criteria = StoppingCriteriaList([
        InterruptCriteria(cancel_event)
    ])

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
            talker_max_new_tokens=512,
            thinker_do_sample=True,
            thinker_temperature=0.7,
            thinker_top_p=0.9,
            thinker_repetition_penalty=1.2,
            thinker_stopping_criteria=criteria,
            talker_stopping_criteria=criteria
        )

    if cancel_event.is_set():
        raise GenerationCancelled()

    new_tokens = text_ids[
        :, inputs["input_ids"].shape[1]:
    ]

    response = processor.batch_decode(
        new_tokens,
        skip_special_tokens=True
    )[0]

    waveform = (
        audio.reshape(-1)
        .detach()
        .float()
        .cpu()
        .numpy()
    )

    output_path = "audio/output.wav"

    sf.write(
        output_path,
        waveform,
        samplerate=24000
    )

    return response, output_path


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
            thinker_use_cache=True,
            talker_use_cache=True,
            talker_max_new_tokens=512,
            thinker_do_sample=False,
            thinker_repetition_penalty=1.15,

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