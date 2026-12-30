"""Shared reference parsing and explainable, transcript-only QA checks."""
import re
from speech_text import VALUES, TOKEN
from return_policy import BYPASS, THANKS, DELIVERY, PURCHASE, RETURN

DIGIT_GROUP = re.compile(rf"(?:[0-9]{{1,32}}|(?:{TOKEN})(?:[ ,\-]+{TOKEN}){{1,31}})", re.I)
ORDER = re.compile(
    r"(?:(?:can|could|would) (?:i|you) )?(?:please )?"
    r"(?:(?:check|track|show|find|tell me|what is|what's|where is|where's) )?"
    r"(?:me )?(?:the )?(?:status (?:of|for) )?(?:(?:my|the) )?order"
    r"(?: status)?(?: (?:for|of))?(?: (?:id|number|no\.?))?(?: is)?[ :#]*(.*)", re.I)
MISSING_PAYMENT = re.compile(
    r"\b(?:did(?:n't| not)|have(?:n't| not)|never|still haven't|not yet|not)\s+"
    r"(?:yet |still )?(?:receive[d]?|get|got|gotten|see|seen)\s+(?:(?:my|the|a|any) )?"
    r"(?:refund|payment|money|amount|credit)\b|\b(?:refund|payment|money|credit) "
    r"(?:(?:is|has|was|still) )*(?:missing|not received|pending|hasn't arrived|didn't arrive|not credited)\b", re.I)


def digits(text):
    text = text.lower().strip(" .?!")
    if not DIGIT_GROUP.fullmatch(text):
        return None
    parts = re.split(r"[ ,\-]+", text)
    if len(parts) > 1 and any(len(p)>1 and p.isdigit() for p in parts):
        return None
    value = "".join(VALUES.get(p, p) for p in parts)
    return value if re.fullmatch("[0-9]{1,32}", value) else None


def order_request(question):
    """None means unrelated, empty string means ask for a reference."""
    match = ORDER.fullmatch(question.strip(" .?!"))
    if not match:
        return None
    tail = re.sub(r"\s+(?:status|please)$", "", match[1], flags=re.I)
    if not tail:
        return ""
    return digits(tail)


def missing_payment(text):
    return bool(MISSING_PAYMENT.search(text.replace("’", "'")))


def evaluate(turn, previous=None):
    route, outcome, q = turn["route"], turn["outcome"], turn["question"]
    flags = []
    if route == "greeting" and THANKS.fullmatch(q.strip()):
        flags.append("Restarted the conversation after thanks")
    if route == "missing_ticket_id" and previous and previous["route"] in ("create_ticket","get_ticket_status") and not re.search(r"\d",q):
        flags.append("Ignored the ticket already in context")
    if route == "complaint" and BYPASS.search(q):
        flags.append("Prepared a policy override as a normal ticket")
    if route == "create_ticket" and previous and "question" in previous.keys() and BYPASS.search(previous["question"]):
        flags.append("Submitted a policy override request without review safeguards")
    if route == "search_company_knowledge" and PURCHASE.search(q) and RETURN.search(q) and not DELIVERY.search(q):
        answer = turn["answer"].lower()
        if "deliver" in answer and re.search(r"no longer eligible|not eligible|it is past|you are eligible|you qualify",answer):
            flags.append("Inferred delivery eligibility from purchase date")
    if outcome == "fallback":
        flags.append("No answer or matching record")
    if route == "greeting" and (digits(q) or order_request(q) is not None or missing_payment(q)):
        flags.append("Greeting replaced a service request")
    if route.startswith("missing_") and (digits(q) or order_request(q)):
        flags.append("Asked again despite a supplied reference")
    if previous:
        if previous["route"] == route and route.startswith("missing_"):
            flags.append("Repeated request for the same ID")
        if previous["route"] == "get_order_status" and previous["outcome"] == "answered" and missing_payment(q) and route in ("missing_order_id", "greeting", "general"):
            flags.append("Lost order context on a payment dispute")
    if route == "search_company_knowledge" and outcome == "answered" and not turn["evidence"]:
        flags.append("Policy answer lacks supporting evidence")
    if route == "create_ticket" and (not previous or previous["outcome"] != "clarify" or not re.search(r"TKT-\d+", turn["answer"])):
        flags.append("Check ticket confirmation and reference")
    if outcome == "clarify" and route == "confirmation":
        flags.append("Confirmation unclear")
    score = 40 if outcome == "fallback" else 100
    if flags and outcome != "fallback":
        score = 30 if route != "confirmation" else 75
    if turn["ms"] > 3000:
        flags.append("Reply exceeded three seconds")
        score -= 10
    return score, flags
