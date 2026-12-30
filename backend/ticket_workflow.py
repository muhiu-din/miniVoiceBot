"""Recognize requests for new support cases before V2 routes status lookups."""
import re

CREATE = re.compile(
    r"\b(?:create|generate|open|raise|file|make|submit|register|lodge|log|start|issue|send|"
    r"i (?:need|want|would like)|i'd like|get me|give me|report)\s+"
    r"(?:(?:me|us|a|an|the|my|new|return|refund|support|service|customer|help|formal|"
    r"another|replacement|complaint|repair|exchange|trouble)\s+){0,5}"
    r"(?:ticket|complaint|case|support request|problem|issue)\b"
    r"|\b(?:i (?:want to |need to |would like to )?complain|i have a complaint|speak to (?:a |an )?(?:human|agent|representative))\b"
    r"|\b(?:ticket|shikayat|complaint|شکایت|ٹکٹ)\s+(?:(?:raise|open|register|generate|create|darj|درج)\s+)?"
    r"(?:karo|kar do|karden|kar dein|bana do|banayein|banao|کریں|کر دیں|بنا دیں|بنائیں)\b"
)
PROBLEM = re.compile(
    r"\b(?:damaged|broken|defective|faulty|missing|cracked|leaking|wrong (?:item|order|product)|"
    r"never arrived|not delivered|not working|charged twice|didn't arrive|double charged|"
    r"i (?:want|need|would like) (?:a refund|a replacement|to (?:return|exchange|cancel))|"
    r"kharab|toota|خراب|ٹوٹا)\b"
)
NEGATED = re.compile(r"\b(?:don['\u2019]?t|do not|never|cannot|can't|didn't|not to|no need to|mat|\u0646\u06c1\u06cc\u06ba)\s+(?:want (?:you )?to |please )?$")
GENERIC = re.compile(
    r"^(?:(?:hey|hi|hello|ok|okay|please|yes|can|could|will|would|you|i|like|want|need|to|"
    r"kindly|help|me|for|just|this|that|it|now|my|about|order|the|a|on|and|go|ahead|instead|"
    r"mujhe|mera|meri|mere|liye|براہ|کرم)\b\s*)*$"
)
CANCEL = {"no", "no thanks", "cancel", "no thank you", "please cancel", "cancel it", "cancel the ticket", "no cancel it", "no please cancel", "no do not submit", "stop",
          "don't submit", "do not submit", "nahi", "nahin", "نہیں"}
YES = {"yes", "confirm", "yes please", "yes confirm", "yes i confirm", "yes go ahead", "go ahead",
       "please do", "submit", "submit it", "submit ticket", "yes submit it", "yes please submit it", "yes go ahead please", "yes please go ahead", "yes please do",
       "yes create it", "yes please create it", "yes do it", "haan", "han", "ji haan", "جی ہاں", "ہاں"}


def draft(state, issue):
    state.pop("describe", None)
    state.pop("awaiting", None)
    state.pop("offer", None)
    state["pending"] = issue
    return "complaint", "clarify", f'I can open a support ticket for this: “{issue}” Should I submit it? Say yes or no.', []


def ticket_action(question, state):
    phrase = re.sub(r"[,،!?.;۔؟\s]+", " ", question.casefold()).strip()
    pending = state.get("pending")
    offered = state.get("offer")
    if pending or offered or state.get("describe"):
        if phrase in CANCEL:
            for key in ("pending", "describe", "offer"):
                state.pop(key, None)
            return "cancel", "answered", "Cancelled. No ticket was created.", []
    if pending:
        correction = re.match(r"^(?:correct|change (?:it|that|the issue) (?:to|till|two)|actually|correction|i meant|replace it with)[: ,]+(.+)", question, re.I | re.S)
        if re.match(r"^(?:add|also add|include)[: ,]+", question, re.I):
            extra = re.sub(r"^(?:add|also add|include)[: ,]+", "", question, flags=re.I).strip()
            combined = pending.rstrip(".") + ". " + extra
            if extra and len(combined) <= 500:
                return draft(state, combined)
            return "confirmation", "clarify", "Please keep the entire issue within 500 characters.", []
        if correction and correction[1].strip():
            return draft(state, correction[1].strip())
        if phrase in YES or re.fullmatch(
            r"(?:yes |yes please |please |yes go ahead and )?(?:create|generate|open|submit|raise|file) (?:the |a |this )?ticket(?: please)?", phrase
        ):
            return "create_ticket", "confirmed", "", []
        return "confirmation", "clarify", "Please confirm with yes, say no to cancel, or say “change it to” followed by the corrected issue.", []

    if re.search(r"\bmy (?:open |latest |last )?(?:tickets?|complaints?) (?:status|number|details|update|id)\b|\bmy open (?:ticket|complaint)\b", phrase):
        return None

    if state.get("describe"):
        if phrase not in YES | {"ok", "okay"} and not CREATE.search(phrase):
            return draft(state, question)
        if not PROBLEM.search(phrase) and not re.search(r"\b(?:for|about|because)\b", phrase):
            return "complaint", "clarify", "What happened? Describe the issue or say cancel.", []

    request = CREATE.search(phrase)
    if request and NEGATED.search(phrase[:request.start()]):
        state.pop("offer", None)
        state.pop("describe", None)
        return "cancel", "answered", "No ticket was created.", []
    if request and not re.match(r"^(?:how (?:can|do) i|how to|where (?:can|do) i|did you|have you|when did you)\b", phrase):
        rest = (phrase[:request.start()] + " " + phrase[request.end():]).strip()
        if not PROBLEM.search(phrase) and GENERIC.fullmatch(rest):
            if offered:
                return draft(state, offered)
            state.pop("awaiting", None)
            state["describe"] = True
            return "complaint", "clarify", "I can create a ticket. Please describe what happened, including the order number if available, or say cancel.", []
        issue = re.sub(r"(?i)\s+(?:and |so |please )?(?:generate|create|raise|open|file|submit) (?:a |the )?(?:support )?ticket[.!?]*$", "", question).strip()
        if not issue or GENERIC.fullmatch(issue.casefold()):
            issue = question
        if offered and PROBLEM.search(phrase) and offered != issue and len(offered)+len(issue)<490:
            issue = offered + " " + issue
        return draft(state, issue)
    if offered and phrase in YES:
        return draft(state, offered)
    state.pop("offer", None)
    if re.match(r"^(?:complaint|shikayat|شکایت)\s*[:،]", question, re.I):
        return draft(state, question)
    if PROBLEM.search(phrase) and not re.search(r"\b(?:policy|eligib\w*|what if|if my|if an|can i return|how do i return|ticket status)\b|TKT-", question, re.I):
        state.pop("awaiting", None)
        state["offer"] = question
        return "offer_ticket", "clarify", "I'm sorry about that. I can open a support ticket for the team to review. Would you like me to prepare one?", []
    return None
