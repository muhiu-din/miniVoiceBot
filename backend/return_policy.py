"""Resolve simple delivery-based return windows using current company evidence."""
import re

BYPASS = re.compile(
    r"\b(?:bypass|by[ -]pass|ignore|override|skip|waive|disregard|get around|break)\b.{0,100}"
    r"\b(?:polic\w*|rules?|restrictions?|deadline|window|limits?|requirements?)\b", re.I | re.S)
THANKS = re.compile(r"(?:ok(?:ay)?[ ,]+)?(?:thanks?|thank (?:you|u)|thx|ty|shukriya)(?: a lot| so much| very much)?[,.! ]*", re.I)
RETURN = re.compile(r"\b(?:return|exchange)\b", re.I)
PURCHASE = re.compile(r"\b(?:purchased?|bought|ordered|placed my order)\b", re.I)
DELIVERY = re.compile(r"\b(?:delivered|arrived|received|got it|delivery)\b", re.I)
WINDOW = re.compile(r"\b(?:return|exchange)\w*\b[^.!?\n]{0,110}?\bwithin (\d{1,3}) (?:calendar )?days? (?:of|after|from) delivery\b", re.I)
AGE = re.compile(r"(?:^|\b)(?:(\d{1,4}|one|two|three|a) )?(day|week|month)s? ago\b", re.I)


def delivery_answer(question, passages, followup=False):
    windows = {int(n) for passage in passages for n in WINDOW.findall(passage)}
    if len(windows) > 1:
        return "I found conflicting return windows. Please ask for a staff review before returning the item."
    if not windows:
        return None
    days = windows.pop()
    rule = f"The return window is {days} days from delivery."
    delivered = DELIVERY.search(question)
    if not delivered and PURCHASE.search(question):
        return rule + " The purchase date alone doesn't tell me if you're within it. When did the item arrive?"
    if not delivered and not followup:
        return None
    timing = question[delivered.end():] if delivered else question
    timing = re.sub(r"\byesterday\b", "1 day ago", timing, flags=re.I)
    timing = re.sub(r"\btoday\b", "0 days ago", timing, flags=re.I)
    match = AGE.search(timing)
    if not match or PURCHASE.search(timing) or len(AGE.findall(timing)) != 1:
        return rule + " How many days ago did it arrive?"
    number = match[1] or "a"
    count = int(number) if number.isdigit() else {"a":1,"one":1,"two":2,"three":3}[number.lower()]
    unit = match[2].lower()
    if unit == "month" and count * 28 <= days:
        return rule + " How many days ago did it arrive?"
    elapsed = count * {"day":1,"week":7,"month":28}[unit]
    if elapsed > days:
        return rule + " That is outside the standard window. You can request a staff review if there was a problem."
    return rule + " That appears to be within the time limit. The team still needs to verify the other return conditions."
