import torch
import sys
import json

from transformers import (
    AutoModelForSeq2SeqLM,
    AutoTokenizer
)

from IndicTransToolkit import IndicProcessor


MODEL_ID = "ai4bharat/indictrans2-en-indic-dist-200M"

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

tokenizer = AutoTokenizer.from_pretrained(
    MODEL_ID,
    trust_remote_code=True
)

model = AutoModelForSeq2SeqLM.from_pretrained(
    MODEL_ID,
    trust_remote_code=True
).to(DEVICE)

model.eval()
model.config.use_cache = False
model.generation_config.use_cache = False

processor = IndicProcessor(inference=True)


def translate_to_urdu(text):

    sentences = processor.preprocess_batch(
        [text],
        src_lang="eng_Latn",
        tgt_lang="urd_Arab"
    )

    inputs = tokenizer(
        sentences,
        padding=True,
        truncation=True,
        return_tensors="pt"
    ).to(DEVICE)

    with torch.inference_mode():

        outputs = model.generate(
            **inputs,
            max_new_tokens=256,
            num_beams=5,
            use_cache=False
        )

    decoded = tokenizer.batch_decode(
        outputs,
        skip_special_tokens=True
    )

    translations = processor.postprocess_batch(
        decoded,
        lang="urd_Arab"
    )

    return translations[0]


if __name__ == "__main__":

    if "--worker" in sys.argv:

        print("READY", flush=True)

        for line in sys.stdin:

            try:
                request = json.loads(line)

                translation = translate_to_urdu(
                    request["text"]
                )

                print(
                    json.dumps(
                        {"text": translation},
                        ensure_ascii=False
                    ),
                    flush=True
                )

            except Exception as e:

                print(
                    json.dumps({"error": str(e)}),
                    flush=True
                )

    else:

        while True:

            text = input("English: ").strip()

            if text.lower() in ["exit", "quit"]:
                break

            if text:
                print("Urdu:", translate_to_urdu(text))
