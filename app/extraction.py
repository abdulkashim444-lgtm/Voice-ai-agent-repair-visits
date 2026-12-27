"""
Detail extraction: free text (Hindi / English / Hinglish) -> structured JSON.

Two paths:
1. If OPENAI_API_KEY is set, use LangChain with a chat model and
   structured output (pydantic schema below).
2. Otherwise use a small rule-based extractor so the demo runs offline.
   The rules cover the phrases used in mock data and test cases; anything
   it cannot parse is marked unclear and goes to a human, which is the
   safe behaviour anyway.
"""
import os
import re
import logging
from typing import Optional

from pydantic import BaseModel, Field

log = logging.getLogger(__name__)


class VisitDetails(BaseModel):
    appliance_problem: Optional[str] = Field(default=None, description="Problem with the appliance, short phrase")
    landmark: Optional[str] = Field(default=None, description="Address landmark mentioned by customer")
    preferred_slot: Optional[str] = Field(default=None, description="Preferred slot like 09:00, 11:00, 13:00, 15:00")
    intent: str = Field(default="unclear", description="confirm / cancel / reschedule / unclear / urgent / do_not_call")
    urgent: bool = False
    do_not_call: bool = False
    unclear: bool = False


# keyword groups - Hindi (roman) + English mixed, as customers actually speak
URGENT_WORDS = ["burning smell", "jalne ki smell", "jalne ki boo", "smoke", "dhuaan", "dhuan",
                "sparking", "chingaari", "shock lag", "aag", "fire"]
DO_NOT_CALL_WORDS = ["do not call", "don't call", "call mat karo", "phone mat karo",
                     "dobara call nahi", "pareshan mat karo"]
CANCEL_WORDS = ["will not be home", "ghar par nahi", "ghar pe nahi", "nahi rahunga",
                "nahi rahungi", "cancel kar do", "cancel", "mat aana", "nahi chahiye"]
VAGUE_WORDS = ["sometime", "maybe", "shayad", "kabhi bhi", "dekhte hain", "pata nahi"]
LANDMARK_WORDS = ["paas", "near", "saamne", "opposite", "bagal", "peeche", "behind", "landmark"]
PROBLEM_HINTS = ["nahi kar raha", "nahi ho raha", "awaaz", "slow", "line aa", "band",
                 "kharab", "problem", "issue", "leak", "ghoom nahi", "thanda nahi",
                 "cooling nahi", "garam nahi", "not working", "not cooling", "noise"]


def _find_slot(text: str) -> Optional[str]:
    """Map spoken time to one of the 4 fixed slots. None if not clear."""
    t = text.lower()
    # explicit clock times first: "9 baje", "11 baje", "1 baje", "3 baje", "10:30"
    m = re.search(r"\b(9|10|11|12|1|2|3|4|5)\s*(baje|:00|:30|am|pm)\b", t)
    if m:
        hour = int(m.group(1))
        # afternoon hours spoken as 1,2,3 mean 13,14,15
        if hour in (1, 2, 3, 4, 5):
            hour += 12
        # snap to nearest real slot
        slots = [9, 11, 13, 15]
        nearest = min(slots, key=lambda s: abs(s - hour))
        return f"{nearest:02d}:00"
    if "subah" in t or "morning" in t:
        return "09:00"
    if "dopahar" in t or "afternoon" in t:
        return "13:00"
    if "shaam" in t or "evening" in t:
        return "15:00"
    return None


def extract_with_rules(text: str, appliance: str = "") -> VisitDetails:
    t = text.lower().strip()
    details = VisitDetails()

    if any(w in t for w in DO_NOT_CALL_WORDS):
        details.intent = "do_not_call"
        details.do_not_call = True
        return details

    if any(w in t for w in URGENT_WORDS):
        details.intent = "urgent"
        details.urgent = True
        details.appliance_problem = text.strip()
        return details

    if any(w in t for w in CANCEL_WORDS):
        details.intent = "cancel"
        return details

    # split into parts by comma, classify each part
    parts = [p.strip() for p in text.split(",") if p.strip()]
    for part in parts:
        low = part.lower()
        if any(w in low for w in LANDMARK_WORDS) and details.landmark is None:
            details.landmark = part
        elif any(w in low for w in PROBLEM_HINTS) and details.appliance_problem is None:
            details.appliance_problem = part
    # if nothing matched, keep whole text as problem (better than losing it)
    if details.appliance_problem is None and parts:
        details.appliance_problem = parts[0]

    details.preferred_slot = _find_slot(text)

    # vague timing like "sometime after lunch, maybe" -> unclear
    if any(w in t for w in VAGUE_WORDS) or details.preferred_slot is None:
        details.unclear = True
        details.intent = "unclear"
    else:
        details.intent = "confirm"
    return details


def extract_details(text: str, appliance: str = "") -> VisitDetails:
    """Main entry point. Uses LLM when a key is available, rules otherwise."""
    if os.getenv("OPENAI_API_KEY"):
        try:
            return _extract_with_llm(text, appliance)
        except Exception as e:  # never crash the call flow on LLM failure
            log.warning("LLM extraction failed (%s), falling back to rules", e)
    return extract_with_rules(text, appliance)


def _extract_with_llm(text: str, appliance: str) -> VisitDetails:
    from langchain_openai import ChatOpenAI
    from langchain_core.prompts import ChatPromptTemplate

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "You extract visit details from a home appliance repair customer reply. "
         "The reply may be Hindi, English or Hinglish. Slots are only 09:00, 11:00, 13:00, 15:00. "
         "If timing is vague (maybe, sometime), set unclear=true. "
         "Burning smell, smoke or sparking means urgent=true. "
         "'Do not call again' means do_not_call=true."),
        ("human", "Appliance: {appliance}\nCustomer said: {text}"),
    ])
    model = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    chain = prompt | model.with_structured_output(VisitDetails)
    return chain.invoke({"appliance": appliance, "text": text})
