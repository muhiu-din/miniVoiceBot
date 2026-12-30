import re


# ==========================================
# 1. ROMAN URDU VOCABULARY
# ==========================================

ROMAN_URDU_WORDS = {

    "mera", "meri", "mere",

    "mujhe", "mujhay", "mujko",

    "hum", "hamara", "hamari",

    "aap", "aapka", "aapki", "apka",

    "kya", "kia", "kab", "kahan",

    "kaise", "kyun", "kese",

    "kitna", "kitni", "kitne",

    "hai", "hain", "hoon", "hun",

    "hoga", "hogi", "hogaya",

    "ayega", "aayega", "aega",

    "milega", "milegi",

    "sakta", "sakti", "saktay",

    "karna", "karni", "karo",

    "wapas", "batao", "batayein",

    "chahiye", "zaroori",

    "nahi", "nahin",

    "mein", "din", "liye",

    "jayega", "jayegi",

    "kar", "raha", "rahi"

}


# ==========================================
# 2. LANGUAGE DETECTION
# ==========================================

def detect_csr_language(text: str) -> str:

    if not isinstance(text, str) or not text.strip():

        raise ValueError(
            "Text cannot be empty."
        )

    # Detect Urdu / Arabic-script characters

    if re.search(r"[\u0600-\u06FF]", text):

        return "urdu"

    # Normalize English and Roman Urdu text

    words = set(

        re.findall(

            r"[a-z]+",

            text.lower()

        )

    )

    # Find matching Roman Urdu vocabulary

    matches = words.intersection(
        ROMAN_URDU_WORDS
    )

    if len(matches) >= 2:

        return "roman_urdu"

    return "english"


# ==========================================
# 3. LANGUAGE-SPECIFIC INSTRUCTIONS
# ==========================================

LANGUAGE_INSTRUCTIONS = {

    "english": (
        "Respond entirely in natural professional "
        "English. Do not use Urdu or Roman Urdu."
    ),

    "roman_urdu": (
        "Respond in natural Pakistani Roman Urdu "
        "using English letters. Address the customer "
        "respectfully using Aap. Use familiar English "
        "business terms where appropriate. "
        "Do not use Urdu script or informal pronouns."
    ),

    "urdu": (
        "Respond in fluent professional Pakistani "
        "Urdu using Urdu script. Preserve all factual "
        "numbers and durations. Use natural Urdu "
        "grammar and respectful language."
    )

}


# ==========================================
# 4. LOCALIZED FALLBACK RESPONSES
# ==========================================

FALLBACK_RESPONSES = {

    "english": (
        "I don't have enough confirmed information "
        "to answer that question."
    ),

    "roman_urdu": (
        "Maazrat, mere paas is sawal ka jawab "
        "dene ke liye tasdeeq shuda maloomat "
        "maujood nahi hain."
    ),

    "urdu": (
        "معذرت، میرے پاس اس سوال کا جواب دینے "
        "کے لیے تصدیق شدہ معلومات موجود نہیں ہیں۔"
    )

}


# ==========================================
# 5. TEST LANGUAGE DETECTION
# ==========================================

if __name__ == "__main__":

    questions = [

        "How long does a refund take?",

        "Mera refund kitne din mein ayega?",

        "میرا ریفنڈ کتنے دن میں آئے گا؟",

        "Can I return my product?",

        "Kya main product wapas kar sakta hoon?",

        "Where is my order 1002?",

        "Mera order kahan hai?",

        "Hello, how are you?",

        "Return karne ke liye receipt zaroori hai?"

    ]

    for question in questions:

        language = detect_csr_language(
            question
        )

        print("\n" + "=" * 50)

        print("QUESTION:", question)

        print("LANGUAGE:", language)

        print(
            "INSTRUCTION:",
            LANGUAGE_INSTRUCTIONS[language]
        )