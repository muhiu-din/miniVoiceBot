import json

from conversation import model, tokenizer

from extractor import extract_facts


raw_text = """
My name is Ali.

I study Artificial Intelligence at Air University.

I specialize in Python, Next.js and machine learning.

I prefer communicating in Urdu.

I want to become an AI engineer.
"""


result = extract_facts(

    raw_text,

    model,

    tokenizer
)


print(

    json.dumps(

        result,

        indent=4,

        ensure_ascii=False
    )
)