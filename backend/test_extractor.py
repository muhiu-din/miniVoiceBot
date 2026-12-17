import json

from pydantic import ValidationError

from extractor import parse_extraction


RAW_TEXT = """
My name is Ali.
I specialize in Python.
""".strip()


valid_output = {

    "facts": [

        {

            "category": "identity",

            "subject": "User",

            "attribute": "name",

            "value": "Ali",

            "text": "The user's name is Ali.",

            "evidence": "My name is Ali."
        }
    ]
}


# ============================
# VALID JSON
# ============================

result = parse_extraction(

    json.dumps(valid_output),

    RAW_TEXT
)


assert result.facts[0].value == "Ali"

print("PASS: Valid JSON accepted")


# ============================
# INVALID JSON
# ============================

try:

    parse_extraction(

        "This is not JSON",

        RAW_TEXT
    )

except ValidationError:

    print("PASS: Invalid JSON rejected")

else:

    raise AssertionError(
        "Invalid JSON was accepted"
    )


# ============================
# INVALID SCHEMA
# ============================

try:

    parse_extraction(

        '{"facts": [{"name": "Ali"}]}',

        RAW_TEXT
    )

except ValidationError:

    print("PASS: Invalid schema rejected")

else:

    raise AssertionError(
        "Invalid schema was accepted"
    )


# ============================
# INVENTED EVIDENCE
# ============================

valid_output["facts"][0]["evidence"] = (
    "I graduated from MIT."
)


try:

    parse_extraction(

        json.dumps(valid_output),

        RAW_TEXT
    )

except ValueError:

    print("PASS: Invented evidence rejected")

else:

    raise AssertionError(
        "Invented evidence was accepted"
    )


print("\nAll extraction validation tests passed!")