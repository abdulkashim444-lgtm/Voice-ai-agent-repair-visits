// MongoDB: transcripts, extracted JSON and decision logs.
// These are nested and change shape often (different questions, partial
// extraction), so a document store fits better than fixed columns.

// One saved document: see mongo_example.json

// Query: all cases sent to a human, latest first
db.decision_logs.find({ sent_to_human: true }).sort({ created_at: -1 })

// Query: urgent cases only
db.decision_logs.find({ human_reason: /urgent/i })

// Query: transcript of one visit
db.call_transcripts.findOne({ visit_id: "V1" })
