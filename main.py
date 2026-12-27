"""
Demo runner: simulates calls to all 10 customers, then builds the schedule.

Run:  python main.py
No API keys or docker needed for the demo (see README for real setup).
"""
import json
import logging
from datetime import date, timedelta

from app.graph import build_graph, setup_langsmith
from app.agents import decision_agent
from app.mock_data import technicians, visits, waiting_list, demo_responses
from app.storage import Store

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def run_one_call(app, store, visit, key, text):
    state = app.invoke({"visit": visit, "key_pressed": key, "customer_text": text})
    store.save_call_response(visit["visit_id"], key, state["response"], state["agent_reply"])
    store.save_transcript({
        "visit_id": visit["visit_id"],
        "customer": visit["customer"],
        "transcript": state.get("transcript", []),
        "extracted_json": state.get("details"),
        "response": state["response"],
    })
    store.save_decision_log({
        "visit_id": visit["visit_id"],
        "customer": visit["customer"],
        "response": state["response"],
        "sent_to_human": bool(state.get("sent_to_human")),
        "human_reason": state.get("human_reason", ""),
    })
    return state


def main():
    setup_langsmith()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    store = Store()
    store.seed(technicians, visits, waiting_list, tomorrow)
    app = build_graph()

    print(f"\n=== Calling 10 customers for visits on {tomorrow} ===\n")
    results = []
    for visit in visits:
        resp = demo_responses[visit["visit_id"]]
        state = run_one_call(app, store, visit, resp["key"], resp["text"])
        results.append(state)
        print(f"{visit['visit_id']} {visit['customer']} ({visit['appliance']}, "
              f"{visit['technician_id']} {visit['slot']}) key={resp['key']} "
              f"-> {state['response']}")
        print(f"   agent: {state['agent_reply']}")
        if state.get("details"):
            print(f"   json : {json.dumps(state['details'], ensure_ascii=False)}")

    print("\n=== Decision agent: tomorrow's schedule ===\n")
    schedule = decision_agent(results, waiting_list, store, tomorrow)
    for row in schedule:
        print(f"{row['technician_id']} {row['slot']}  {row['customer']:<16} "
              f"({row['visit_id']}) - {row['reason']}")

    print("\n=== SQL result: schedule by technician ===\n")
    for row in store.schedule_by_technician(tomorrow):
        print(row)

    print("\n=== Cases sent to human (Mongo-style query) ===\n")
    for doc in store.human_cases():
        print(doc["visit_id"], doc["customer"], "-", doc["human_reason"])


if __name__ == "__main__":
    main()
