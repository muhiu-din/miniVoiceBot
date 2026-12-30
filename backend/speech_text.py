"""Adapt written references for local speech without changing the transcript."""
import re

DIGITS = "zero one two three four five six seven eight nine".split()
VALUES = {name: str(i) for i, name in enumerate(DIGITS)}
VALUES["oh"] = "0"
TOKEN = r"(?:\d+|" + "|".join(VALUES) + ")"
REFERENCE = re.compile(
    rf"\b(ticket|t[ .-]*k[ .-]*t|order)\s*(?:number\s*|#\s*)?"
    rf"(?:t[ .-]*k[ .-]*t[ -]*)?({TOKEN}(?:[ ,]+{TOKEN})*)\b", re.I
)


def normalize_refs(text):
    def replace(match):
        parts = re.split(r"[ ,]+", match[2].lower())
        digits = "".join(VALUES.get(word, word) for word in parts)
        if len(parts) > 1 and any(len(p) > 1 and p.isdigit() for p in parts):
            return match[0]
        if len(parts) == 1 and not parts[0].isdigit():
            return match[0]
        return ("order " if match[1].lower() == "order" else "ticket TKT-") + digits

    return REFERENCE.sub(replace, text)


def cardinal(n):
    if n < 10:
        return DIGITS[n]
    if n < 20:
        return "ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()[n-10]
    if n < 100:
        prefix = "twenty thirty forty fifty sixty seventy eighty ninety".split()[n//10-2]
        remainder = n % 10
    else:
        scale = 100 if n < 1000 else 1000
        prefix = cardinal(n // scale) + (" hundred" if scale == 100 else " thousand")
        remainder = n % scale
    return prefix + (" " + cardinal(remainder) if remainder else "")


def verbalize(match):
    digits = match[0]
    before = match.string[:match.start()]
    unit = re.match(r"\s+(?:hours?|days?|months?|years?|rupees|business|minutes?|weeks?)\b",
                    match.string[match.end():], re.I)
    if len(digits) <= 6 and not digits.startswith("0") and (unit or len(digits) <= 2) and not re.search(
            r"(?:T K T,|order|ticket|number)\s*$", before, re.I):
        return cardinal(int(digits))
    return " " + " ".join(DIGITS[int(c)] for c in digits) + " "


def speech_parts(text):
    # MMS has separate English and Urdu vocabularies. Keep each script audible.
    text = re.sub(r"\bTKT-(?=[0-9])", "T K T, ", text)
    text = re.sub(r"[0-9]+", verbalize, text)
    for part in re.findall(r"[\u0600-\u06ff]+(?:\s+[\u0600-\u06ff]+)*|[^\u0600-\u06ff]+", text):
        language = "ur" if "\u0600" <= part[0] <= "\u06ff" else "en"
        for chunk in re.findall(r".{1,180}(?:\s+|$)|.{180}", " ".join(part.split())):
            if any(c.isalnum() for c in chunk):
                yield chunk.strip(), language
