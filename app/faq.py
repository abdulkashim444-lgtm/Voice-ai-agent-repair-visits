# small FAQ + price list for RAG
# if a question is not covered here, agent should say it does not know

faq_docs = [
    {"topic": "visit charge", "text": "The visit charge is Rs 299. It is adjusted in the final bill if you get the repair done with us."},
    {"topic": "warranty", "text": "We give 90 days warranty on the repaired part and 30 days on the service."},
    {"topic": "timing", "text": "Technicians visit between 9 AM and 6 PM. Slots are 9, 11, 1 and 3."},
    {"topic": "payment", "text": "You can pay by UPI, card or cash after the work is done. No advance payment."},
    {"topic": "ac service price", "text": "AC general service costs Rs 499. Gas refill starts at Rs 2499 depending on the AC type."},
    {"topic": "washing machine service price", "text": "Washing machine general service costs Rs 399."},
    {"topic": "spare parts", "text": "Spare parts are charged extra as per company price list. The technician will tell the price before fitting any part."},
    {"topic": "reschedule", "text": "You can reschedule free of cost up to 2 hours before the visit."},
]

# simple keyword matching instead of embeddings, enough for this size
# (in real project this would be a vector store, see README)
def search_faq(question):
    q = question.lower()
    best = None
    best_score = 0
    for doc in faq_docs:
        words = doc["topic"].split() + doc["text"].lower().split()
        score = sum(1 for w in set(words) if len(w) > 3 and w in q)
        # topic match counts more
        if doc["topic"] in q:
            score += 3
        if score > best_score:
            best_score = score
            best = doc
    if best_score < 2:
        return None
    return best
