# Flow diagram

```mermaid
flowchart TD
    A[Booking platform: tomorrow's 10 visits] --> B[Calling agent<br/>Press 1 confirm / 2 cancel / 3 reschedule]
    B -->|1 or 3| C[Detail agent<br/>problem, landmark, preferred slot<br/>Hindi/English text to JSON]
    B -->|2 cancel| F[Save response, free the slot]
    B -->|no answer| G[Save no-answer, retry call + SMS]
    B -->|wrong key e.g. 7| H[Human handoff]
    C -->|question| I{RAG: answer in<br/>FAQ / price list?}
    I -->|yes| J[Answer from FAQ]
    I -->|no| H
    C -->|urgent: burning smell| H
    C -->|unclear time| H
    C -->|do not call| K[Set do-not-call flag]
    C -->|clear details| L[Confirmed / rescheduled]
    F --> M[Decision agent]
    G --> M
    K --> M
    L --> M
    H --> M
    M --> N[Final schedule per technician<br/>freed slots filled from waiting list<br/>one-line reason for every choice]
    M --> O[(PostgreSQL: visits, responses, schedule)]
    C --> P[(MongoDB: transcripts, extracted JSON, decision logs)]
```
