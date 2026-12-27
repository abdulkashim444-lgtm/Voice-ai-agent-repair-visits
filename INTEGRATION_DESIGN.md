# Integration design (one page, no code)

How this agent system plugs into an existing booking platform.

## Flow in production
1. Every evening (say 6 PM) a cron job asks the booking platform for
   tomorrow's visits and the waiting list.
2. For each visit, the system places a call through a telephony provider
   (Exotel / Twilio). The IVR plays the press 1/2/3 prompt; speech after
   that goes through speech-to-text, then the LangGraph flow in this repo.
3. Results are written back to the booking platform, and the final
   schedule is pushed so technician apps update.

## APIs we would expose
| Endpoint | Purpose |
|---|---|
| `POST /calls/start` | Start confirmation calls for a date (body: visit ids) |
| `GET /schedule?date=YYYY-MM-DD` | Final schedule by technician |
| `GET /human-queue` | Cases waiting for a human, with reason |
| `POST /human-queue/{id}/resolve` | Human marks case done, optional new slot |
| `POST /customers/{phone}/do-not-call` | Set do-not-call flag |

## APIs we would call on the booking platform
| Endpoint | Purpose |
|---|---|
| `GET /visits?date=tomorrow` | Fetch tomorrow's visits + waiting list |
| `PATCH /visits/{id}` | Update status: confirmed / cancelled / rescheduled |
| `POST /visits` | Create visit for waiting-list customer given a freed slot |
| `POST /notifications/sms` | Confirmation / retry SMS to customer |

## Webhooks
| Webhook | From | What we do |
|---|---|---|
| `call.completed` | Telephony provider | Save key pressed, recording URL, duration |
| `call.no_answer` | Telephony provider | Mark no-answer, schedule one retry after 1 hour |
| `dtmf.received` | Telephony provider | Route 1/2/3 into the graph; wrong key repeats menu once, then human queue |
| `visit.created` | Booking platform | If visit is for tomorrow and not yet called, add to call list |

All webhooks: verify provider signature, respond 200 fast, process async
(queue), and make handlers idempotent using the provider call id, because
providers retry webhooks.

## Database tables (PostgreSQL)
`technicians`, `customers` (with do_not_call flag), `visits`,
`waiting_list`, `call_responses`, `final_schedule` - full schema in
`db/schema.sql`. Key point: `UNIQUE(technician_id, slot, visit_date)`
on visits and final_schedule, so the same slot can never be double booked
even if two processes run at the same time.

MongoDB collections: `call_transcripts`, `decision_logs`
(see `db/mongo_queries.js`).

## Failure handling
| Failure | Handling |
|---|---|
| Customer does not answer | Save no-answer, one retry after 1 hour, SMS with confirm link, slot released to waiting list only after retry fails |
| Wrong key pressed | Repeat menu once in Hindi + English, second wrong key goes to human queue |
| Speech not understood / vague time | Ask once with fixed slot options, still unclear -> human queue with transcript attached |
| LLM / API down | Rule-based extraction fallback (already in code); if that also fails, human queue. Call flow never crashes silently |
| RAG has no answer | Agent says it does not know and hands to human. It never invents a price |
| Urgent report (burning smell, smoke) | Safety advice first, immediate human/senior technician handoff, visit marked priority |
| Telephony provider down | Calls queued, retry with backoff; if still down by 8 PM, send SMS/WhatsApp confirmation link instead |
| Booking platform API down | Results stored locally first (DB), sync job retries until platform accepts; schedule still generated from local data |
| Duplicate webhook | Idempotency key = provider call id; second delivery is ignored |
| Customer says do not call | Flag in DB checked before every call, number removed from all future call lists |

## Privacy / compliance notes
- Call only customers with an existing booking, in daytime hours.
- Recordings and transcripts stored with visit id, access limited to support team.
- Do-not-call flag is permanent until customer books again themselves.
