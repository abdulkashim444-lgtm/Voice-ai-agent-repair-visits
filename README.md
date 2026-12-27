# Voice AI Agent - Shramii AI/ML Intern Assignment

**Abdul Kasim**

A small agent system that calls customers to confirm tomorrow's home
appliance repair visits, collects details, and builds the technician
schedule. Text simulation (no real calls), mock data only:
10 visits, 3 technicians, 4 customers on the waiting list.

## How to run

No API keys and no docker needed for the demo:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py                  # full demo: 10 calls + final schedule
python tests/run_test_cases.py  # the 8 assignment test cases
```

Optional real setup:

```bash
docker compose up -d            # PostgreSQL + MongoDB
cp .env.example .env            # fill keys you have, all optional
```

Environment variables (all optional):
- `OPENAI_API_KEY` - detail extraction uses LangChain + chat model with
  structured output. Without it, a rule-based Hindi/English extractor runs.
- `LANGSMITH_API_KEY` - LangGraph runs are traced in LangSmith project
  `shramii-voice-agent`. Without it, everything still runs, just untraced.
- `DATABASE_URL` / `MONGO_URL` - real PostgreSQL/MongoDB. Without them,
  demo uses SQLite + a JSON file with the same interface.

## What it does

1. **Calling agent** - "Press 1 to confirm, 2 to cancel, 3 to reschedule."
   Every outcome is saved, including no answer and wrong key.
2. **Detail agent** - for confirm/reschedule, asks appliance problem,
   address landmark and preferred slot. Free text in Hindi, English or
   Hinglish is converted to structured JSON. Customer questions are
   answered from a small FAQ/price list (RAG); if the answer is not
   there, the agent says so and hands over to a human.
3. **Decision agent** - builds tomorrow's schedule per technician, fills
   freed slots from the waiting list (same technician, in order), sends
   unclear/urgent cases to a human, and gives a one-line reason for
   every choice. A technician slot cannot be booked twice.

## Architecture

LangGraph connects the agents with shared state and conditional routing:

```mermaid
flowchart TD
    A[Calling agent<br/>press 1/2/3] -->|1 or 3| B[Detail agent<br/>text to JSON + RAG]
    A -->|2 cancel| E[End: slot freed]
    A -->|no answer| F[End: retry + SMS]
    A -->|wrong key| H[Human handoff]
    B -->|urgent / unclear / unknown answer| H
    B -->|clear| G[Confirmed / rescheduled]
    E --> D[Decision agent]
    F --> D
    G --> D
    H --> D
    D --> S[Final schedule + reasons]
```

Full diagram: `FLOW_DIAGRAM.md`. Integration design: `INTEGRATION_DESIGN.md`.

| File | What is inside |
|---|---|
| `main.py` | Demo runner: 10 simulated calls, then schedule |
| `app/graph.py` | LangGraph wiring, conditional edges, LangSmith setup |
| `app/agents.py` | Calling, detail, decision agents + human handoff |
| `app/extraction.py` | Hindi/English text to JSON (LangChain structured output, rule fallback) |
| `app/faq.py` | FAQ + price list and RAG search |
| `app/mock_data.py` | 10 visits, 3 technicians, waiting list, demo replies |
| `app/storage.py` | PostgreSQL/MongoDB with SQLite/JSON demo fallback |
| `db/schema.sql`, `db/queries.sql` | Postgres schema + schedule query |
| `db/mongo_example.json`, `db/mongo_queries.js` | Saved document + human-cases query |
| `data/finetune_samples.jsonl` | 10 Hindi/English fine-tuning samples |
| `tests/run_test_cases.py` | 8 test cases, writes `TEST_RESULTS.md` |

## Why two databases

**PostgreSQL** holds customers, visits, technicians, waiting list, call
responses and the final schedule. This data is structured, related, and
needs rules - most importantly `UNIQUE(technician_id, slot, visit_date)`,
which makes double booking impossible at the database level, not just in
code. It is also easy to query, for example tomorrow's schedule by
technician (`db/queries.sql`).

**MongoDB** holds call transcripts, extracted JSON and agent decision
logs. These are nested documents whose shape changes - one customer gives
a landmark, another asks a question, extraction may be partial. Forcing
that into fixed columns would mean many empty fields and schema changes
for every new field. As documents they can be stored as-is and queried,
for example all cases sent to a human (`db/mongo_queries.js`).

## RAG note

The FAQ is only 8 short documents, so search is keyword scoring in
`app/faq.py` instead of embeddings - simpler to explain and enough at
this size. The important behaviour is the fallback: below a match
threshold the agent says it does not know and hands over to a human,
instead of inventing a price. In production I would move the same
documents into a vector store (pgvector or Chroma) with the same
threshold idea.

## Test cases

All 8 cases from the assignment are implemented in
`tests/run_test_cases.py`, actual output in `TEST_RESULTS.md`:
wrong key (7), no answer, confirm-then-cancel, vague time, full slot,
burning smell (urgent), unknown repair cost (RAG miss), do-not-call.

## Demo video script (3 minutes)

1. (0:00) Problem in one line: technicians reaching locked homes.
   Show mock data: 10 visits, 3 technicians, waiting list of 4.
2. (0:30) Run `python main.py`. Point at one Hindi reply becoming JSON.
3. (1:15) Show two cancellations and one no-answer freeing slots, and
   waiting-list customers getting those slots in the final schedule.
4. (1:45) Run `python tests/run_test_cases.py`. Show burning smell ->
   human, unknown cost -> agent admits it does not know.
5. (2:30) Show flow diagram + integration design page, mention
   Postgres unique constraint and Mongo transcripts. End.

## Talking points for the review

- Why LangGraph: the flow has branches and a human handoff, a plain
  chain cannot express "wrong key goes to human, confirm goes to detail".
  State is one dict passed node to node.
- Why words override the key press (case 3): customer pressed 1 then
  said they will not be home. Trusting only the key would send a
  technician to a locked house, which is the exact problem statement.
- Double booking is prevented twice: decision agent tracks taken slots,
  and the DB has a unique constraint as the final guard.
- RAG honesty: unknown price is not guessed, it goes to a human. For a
  repair business, a wrong price quote is worse than a handoff.
- Fallbacks are deliberate: no API key -> rule extractor, no docker ->
  SQLite/JSON, no LangSmith key -> untraced run. The demo never depends
  on a paid service being up.
- What I would do next with more time: real telephony (Exotel) with
  Hindi speech-to-text, embeddings for RAG, retry scheduling, and
  LangSmith evaluation on the 8 test cases as a dataset.

## Submission checklist

- [x] Code + README + setup steps
- [x] Flow diagram (`FLOW_DIAGRAM.md`)
- [x] Integration design page (`INTEGRATION_DESIGN.md`)
- [x] 8 test case results (`TEST_RESULTS.md`)
- [x] 10 JSONL fine-tuning samples (`data/finetune_samples.jsonl`)
- [ ] 3 minute demo video (script above)
- [ ] Two LangSmith traces - set `LANGSMITH_API_KEY`, run once normally
      (successful trace) and once with a wrong-key/urgent case (failed/
      human-handoff trace), share both links
