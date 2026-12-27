"""
The three agents from the assignment, plus a human handoff node.

1. calling_agent  - plays the press 1/2/3 prompt, records every outcome
2. detail_agent   - collects problem / landmark / slot as structured JSON,
                    answers FAQ questions through RAG
3. decision_agent - builds tomorrow's schedule, fills freed slots from the
                    waiting list, sends unclear/urgent cases to a human

LangGraph wiring is in graph.py. Each agent is a plain function taking
state dict -> partial state dict, which keeps them easy to test alone.
"""
import logging
from typing import Optional, TypedDict

from .extraction import extract_details
from .faq import search_faq
from .mock_data import all_slots

log = logging.getLogger(__name__)


class CallState(TypedDict, total=False):
    visit: dict                 # one row from mock_data.visits
    key_pressed: Optional[str]  # "1" / "2" / "3" / other / None = no answer
    customer_text: str          # free text after the key press
    response: str               # confirmed / cancelled / reschedule / no_answer / wrong_key / do_not_call
    agent_reply: str            # what the agent says back
    details: dict               # structured JSON from detail agent
    faq_answer: Optional[str]
    sent_to_human: bool
    human_reason: str
    transcript: list            # list of {speaker, text}


def _say(state: CallState, text: str) -> None:
    state.setdefault("transcript", []).append({"speaker": "agent", "text": text})
    state["agent_reply"] = text


# ---------------- Agent 1: calling ----------------

def calling_agent(state: CallState) -> CallState:
    visit = state["visit"]
    key = state.get("key_pressed")
    state["transcript"] = [{
        "speaker": "agent",
        "text": (f"Namaste {visit['customer']}, main Shramii home service se bol raha hoon. "
                 f"Kal aapke {visit['appliance']} ki visit {visit['slot']} baje booked hai. "
                 "Confirm karne ke liye 1 dabayein, cancel ke liye 2, reschedule ke liye 3."),
    }]
    if state.get("customer_text"):
        state["transcript"].append({"speaker": "customer", "text": state["customer_text"]})

    if key is None:
        state["response"] = "no_answer"
        _say(state, "Call ka koi jawab nahi mila. Hum ek baar phir try karenge, "
                    "aur SMS par bhi details bhej denge.")
    elif key == "1":
        state["response"] = "confirmed"
        _say(state, "Dhanyavaad, aapki visit confirm ho gayi hai. "
                    "Ab kuch details bata dijiye taaki technician taiyaar hokar aaye.")
    elif key == "2":
        state["response"] = "cancelled"
        _say(state, "Theek hai, aapki visit cancel kar di gayi hai. "
                    "Dobara booking ke liye aap kabhi bhi call kar sakte hain.")
    elif key == "3":
        state["response"] = "reschedule"
        _say(state, "Koi baat nahi, hum visit reschedule kar dete hain. "
                    "Aapko kaunsa time sahi rahega?")
    else:
        state["response"] = "wrong_key"
        _say(state, "Maaf kijiye, ye option sahi nahi hai. "
                    "Confirm ke liye 1, cancel ke liye 2, reschedule ke liye 3 dabayein.")
    log.info("%s calling -> %s (key=%s)", visit["visit_id"], state["response"], key)
    return state


def route_after_calling(state: CallState) -> str:
    """Conditional edge: only confirm/reschedule go to the detail agent."""
    if state["response"] in ("confirmed", "reschedule"):
        return "detail"
    if state["response"] == "wrong_key":
        return "human"      # could not understand the menu, human should call
    return "end"            # cancelled / no answer: nothing more to collect


# ---------------- Agent 2: details + RAG ----------------

QUESTION_HINTS = ["how much", "kitna", "kitne", "cost", "charge", "price", "warranty",
                  "payment", "paise", "?", "kya hoga"]


def detail_agent(state: CallState) -> CallState:
    text = (state.get("customer_text") or "").strip()
    visit = state["visit"]

    # customer asked a question instead of giving details -> try RAG first
    if text and any(h in text.lower() for h in QUESTION_HINTS) and len(text.split()) <= 12:
        doc = search_faq(text)
        if doc:
            state["faq_answer"] = doc["text"]
            _say(state, doc["text"])
            state["details"] = {"intent": "question_answered"}
            return state
        # not in FAQ: say so honestly and hand over (assignment requirement)
        state["faq_answer"] = None
        state["details"] = {"intent": "question_unknown"}
        _say(state, "Iska sahi jawab mere paas nahi hai. "
                    "Main aapko hamari team ke ek member se jod raha hoon, woh sahi jaankari denge.")
        state["sent_to_human"] = True
        state["human_reason"] = "Customer question not covered in FAQ/price list"
        return state

    details = extract_details(text, appliance=visit["appliance"])
    state["details"] = details.model_dump()

    if details.do_not_call:
        state["response"] = "do_not_call"
        _say(state, "Samajh gaya, maafi chahte hain. Aapko dobara call nahi kiya jayega.")
    elif details.urgent:
        _say(state, "Ye urgent lag raha hai. Suraksha ke liye appliance band kar dijiye "
                    "aur plug nikaal dijiye. Main abhi aapko senior technician se jod raha hoon.")
        state["sent_to_human"] = True
        state["human_reason"] = "Urgent safety issue reported by customer"
    elif details.intent == "cancel":
        # pressed 1 but then said they will not be home - trust the words
        state["response"] = "cancelled"
        _say(state, "Koi baat nahi, samajh gaya. Aapki kal ki visit cancel kar di hai. "
                    "Jab aap ghar par hon, dobara book kar lijiyega.")
    elif details.unclear:
        _say(state, "Time thoda saaf nahi hua. Hamare slots 9, 11, 1 aur 3 baje ke hain. "
                    "Inme se kaunsa time aapke liye sahi rahega?")
        state["sent_to_human"] = True
        state["human_reason"] = "Preferred time unclear, needs human follow-up"
    else:
        slot = details.preferred_slot or visit["slot"]
        _say(state, f"Bahut badhiya. Kal {slot} baje technician aa jayega. "
                    "Visit se pehle ek SMS bhi aa jayega. Dhanyavaad!")
    log.info("%s detail -> %s", visit["visit_id"], state["details"].get("intent"))
    return state


def route_after_detail(state: CallState) -> str:
    return "human" if state.get("sent_to_human") else "end"


# ---------------- Human handoff ----------------

def human_handoff(state: CallState) -> CallState:
    if not state.get("human_reason"):
        state["human_reason"] = {
            "wrong_key": "Customer pressed a wrong key, menu not understood",
        }.get(state.get("response", ""), "Needs human review")
    state["sent_to_human"] = True
    log.info("%s -> human: %s", state["visit"]["visit_id"], state["human_reason"])
    return state


# ---------------- Agent 3: decision / scheduling ----------------

def decision_agent(results: list, waiting_list: list, store, visit_date: str) -> list:
    """
    Build tomorrow's schedule from all call results.
    Rules:
    - confirmed visit keeps its slot (or moves to preferred slot if free)
    - cancelled / no-answer / do-not-call frees the slot
    - freed slots are offered to the waiting list, same technician only,
      in waiting-list order
    - a slot can never be booked twice (checked here + DB unique constraint)
    Returns list of schedule rows with a one-line reason each.
    """
    schedule = []
    taken = set()   # (technician_id, slot) already booked

    def try_book(visit_id, customer, tech_id, slot, reason):
        if (tech_id, slot) in taken:
            return False
        if not store.book_slot(visit_id, customer, tech_id, slot, visit_date, reason):
            return False
        taken.add((tech_id, slot))
        schedule.append({"visit_id": visit_id, "customer": customer,
                         "technician_id": tech_id, "slot": slot, "reason": reason})
        return True

    freed = []   # (technician_id, slot) that became empty

    for r in results:
        visit = r["visit"]
        tech, slot = visit["technician_id"], visit["slot"]
        details = r.get("details") or {}

        if r.get("sent_to_human"):
            freed.append((tech, slot))
            schedule.append({"visit_id": visit["visit_id"], "customer": visit["customer"],
                             "technician_id": tech, "slot": slot,
                             "reason": f"Sent to human: {r.get('human_reason', 'unclear case')}"})
            continue

        if r["response"] == "confirmed":
            wanted = details.get("preferred_slot") or slot
            if wanted != slot and (tech, wanted) not in taken:
                if try_book(visit["visit_id"], visit["customer"], tech, wanted,
                            f"Customer confirmed and asked for {wanted} slot"):
                    freed.append((tech, slot))
                    continue
            if try_book(visit["visit_id"], visit["customer"], tech, slot,
                        "Customer confirmed the booked slot"):
                continue
            # wanted slot already full
            schedule.append({"visit_id": visit["visit_id"], "customer": visit["customer"],
                             "technician_id": tech, "slot": wanted,
                             "reason": "Asked slot already full, human to offer alternatives"})
            r["sent_to_human"] = True
            r["human_reason"] = "Requested slot already full"

        elif r["response"] == "reschedule":
            wanted = details.get("preferred_slot")
            if wanted and wanted in all_slots and try_book(
                    visit["visit_id"], visit["customer"], tech, wanted,
                    f"Rescheduled to customer preferred slot {wanted}"):
                freed.append((tech, slot))
            else:
                freed.append((tech, slot))
                schedule.append({"visit_id": visit["visit_id"], "customer": visit["customer"],
                                 "technician_id": tech, "slot": slot,
                                 "reason": "Reschedule requested but slot unclear/full, human to call"})
                r["sent_to_human"] = True
                r["human_reason"] = "Reschedule slot unclear or full"

        elif r["response"] == "cancelled":
            freed.append((tech, slot))
        elif r["response"] == "no_answer":
            freed.append((tech, slot))
            schedule.append({"visit_id": visit["visit_id"], "customer": visit["customer"],
                             "technician_id": tech, "slot": slot,
                             "reason": "No answer, slot released and retry call scheduled"})
        elif r["response"] == "do_not_call":
            freed.append((tech, slot))
            store.set_do_not_call(visit["phone"])
            schedule.append({"visit_id": visit["visit_id"], "customer": visit["customer"],
                             "technician_id": tech, "slot": slot,
                             "reason": "Customer asked not to be called again, flagged do-not-call"})

    # fill freed slots from waiting list (same technician, preferred slot first)
    still_waiting = []
    for w in waiting_list:
        match = None
        for tech, slot in freed:
            if tech == w["technician_id"] and slot == w["preferred_slot"]:
                match = (tech, slot)
                break
        if match is None:   # any freed slot of same technician
            for tech, slot in freed:
                if tech == w["technician_id"]:
                    match = (tech, slot)
                    break
        if match and try_book(f"WL-{w['customer'].split()[0]}", w["customer"],
                              match[0], match[1],
                              "Waiting list customer given freed slot"):
            freed.remove(match)
        else:
            still_waiting.append(w["customer"])

    for name in still_waiting:
        log.info("waiting list: %s still waiting (no free slot for their technician)", name)
    return schedule
