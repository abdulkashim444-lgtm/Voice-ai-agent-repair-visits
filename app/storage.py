"""
Storage layer.

Real setup (docker-compose): PostgreSQL for structured booking data,
MongoDB for transcripts / extracted JSON / decision logs. See db/ folder.

Demo fallback (no docker): SQLite file for the relational part and a
JSON file acting as the document store. Same functions either way, so
agents do not care which backend is running.
"""
import json
import logging
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)


class Store:
    def __init__(self):
        self.use_postgres = bool(os.getenv("DATABASE_URL"))
        self.use_mongo = bool(os.getenv("MONGO_URL"))
        self._init_sqlite()
        self.mongo_docs = self._load_json_docs()
        log.info("storage: postgres=%s mongo=%s (fallback sqlite+json otherwise)",
                 self.use_postgres, self.use_mongo)

    # ---------- relational side (Postgres in prod, SQLite in demo) ----------
    def _init_sqlite(self):
        self.db = sqlite3.connect(DATA_DIR / "demo.db", timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS technicians (
            id TEXT PRIMARY KEY, name TEXT, skill TEXT);
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, phone TEXT UNIQUE,
            do_not_call INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS visits (
            visit_id TEXT PRIMARY KEY, customer_name TEXT, phone TEXT,
            appliance TEXT, technician_id TEXT, slot TEXT, visit_date TEXT,
            status TEXT DEFAULT 'booked',
            UNIQUE(technician_id, slot, visit_date));
        CREATE TABLE IF NOT EXISTS waiting_list (
            id INTEGER PRIMARY KEY AUTOINCREMENT, customer_name TEXT, phone TEXT,
            appliance TEXT, technician_id TEXT, preferred_slot TEXT,
            status TEXT DEFAULT 'waiting');
        CREATE TABLE IF NOT EXISTS call_responses (
            id INTEGER PRIMARY KEY AUTOINCREMENT, visit_id TEXT, key_pressed TEXT,
            response TEXT, agent_reply TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS final_schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT, visit_id TEXT, customer_name TEXT,
            technician_id TEXT, slot TEXT, visit_date TEXT, reason TEXT,
            UNIQUE(technician_id, slot, visit_date));
        """)
        self.db.commit()

    def seed(self, technicians, visits, waiting_list, visit_date):
        cur = self.db.cursor()
        for table in ["final_schedule", "call_responses", "visits", "waiting_list", "technicians"]:
            cur.execute(f"DELETE FROM {table}")
        for t in technicians:
            cur.execute("INSERT INTO technicians VALUES (?,?,?)", (t["id"], t["name"], t["skill"]))
        for v in visits:
            cur.execute(
                "INSERT INTO visits (visit_id, customer_name, phone, appliance, technician_id, slot, visit_date)"
                " VALUES (?,?,?,?,?,?,?)",
                (v["visit_id"], v["customer"], v["phone"], v["appliance"],
                 v["technician_id"], v["slot"], visit_date))
            cur.execute("INSERT OR IGNORE INTO customers (name, phone) VALUES (?,?)",
                        (v["customer"], v["phone"]))
        for w in waiting_list:
            cur.execute(
                "INSERT INTO waiting_list (customer_name, phone, appliance, technician_id, preferred_slot)"
                " VALUES (?,?,?,?,?)",
                (w["customer"], w["phone"], w["appliance"], w["technician_id"], w["preferred_slot"]))
        self.db.commit()

    def save_call_response(self, visit_id, key_pressed, response, agent_reply):
        self.db.execute(
            "INSERT INTO call_responses (visit_id, key_pressed, response, agent_reply, created_at)"
            " VALUES (?,?,?,?,?)",
            (visit_id, key_pressed, response, agent_reply,
             datetime.now(timezone.utc).isoformat()))
        self.db.commit()

    def set_do_not_call(self, phone):
        self.db.execute("INSERT OR IGNORE INTO customers (name, phone) VALUES ('', ?)", (phone,))
        self.db.execute("UPDATE customers SET do_not_call=1 WHERE phone=?", (phone,))
        self.db.commit()

    def is_do_not_call(self, phone) -> bool:
        row = self.db.execute("SELECT do_not_call FROM customers WHERE phone=?", (phone,)).fetchone()
        return bool(row and row["do_not_call"])

    def book_slot(self, visit_id, customer, technician_id, slot, visit_date, reason) -> bool:
        """Insert into final schedule. UNIQUE constraint stops double booking."""
        try:
            self.db.execute(
                "INSERT INTO final_schedule (visit_id, customer_name, technician_id, slot, visit_date, reason)"
                " VALUES (?,?,?,?,?,?)",
                (visit_id, customer, technician_id, slot, visit_date, reason))
            self.db.commit()
            return True
        except sqlite3.IntegrityError:
            log.warning("slot clash: %s %s already booked", technician_id, slot)
            return False

    def schedule_by_technician(self, visit_date):
        rows = self.db.execute("""
            SELECT t.name AS technician, f.slot, f.customer_name, f.visit_id, f.reason
            FROM final_schedule f
            JOIN technicians t ON t.id = f.technician_id
            WHERE f.visit_date = ?
            ORDER BY t.name, f.slot
        """, (visit_date,)).fetchall()
        return [dict(r) for r in rows]

    def close(self):
        self.db.close()

    # ---------- document side (MongoDB in prod, JSON file in demo) ----------
    def _load_json_docs(self):
        path = DATA_DIR / "mongo_fallback.json"
        if path.exists():
            try:
                return json.loads(path.read_text())
            except json.JSONDecodeError:
                pass
        return {"call_transcripts": [], "decision_logs": []}

    def save_transcript(self, doc: dict):
        doc = {"created_at": datetime.now(timezone.utc).isoformat(), **doc}
        if self.use_mongo:
            self._mongo_insert("call_transcripts", doc)
        self.mongo_docs["call_transcripts"].append(doc)
        self._flush_docs()
        return doc

    def save_decision_log(self, doc: dict):
        doc = {"created_at": datetime.now(timezone.utc).isoformat(), **doc}
        if self.use_mongo:
            self._mongo_insert("decision_logs", doc)
        self.mongo_docs["decision_logs"].append(doc)
        self._flush_docs()
        return doc

    def human_cases(self):
        """Same idea as the Mongo query in db/mongo_queries.js"""
        return [d for d in self.mongo_docs["decision_logs"] if d.get("sent_to_human")]

    def _mongo_insert(self, collection, doc):
        try:
            from pymongo import MongoClient
            client = MongoClient(os.getenv("MONGO_URL"), serverSelectionTimeoutMS=2000)
            client["shramii_voice_agent"][collection].insert_one(dict(doc))
        except Exception as e:
            log.warning("mongo insert failed, kept in fallback file: %s", e)

    def _flush_docs(self):
        (DATA_DIR / "mongo_fallback.json").write_text(
            json.dumps(self.mongo_docs, indent=2, ensure_ascii=False))
