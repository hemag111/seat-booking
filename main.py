from dotenv import load_dotenv
load_dotenv()
from fastapi.staticfiles import StaticFiles
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
DATABASE_URL = os.environ["DATABASE_URL"]

def get_conn():
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)

class EventCreate(BaseModel):
    name: str
    category: str

@app.post("/events")
def create_event(event: EventCreate):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO events (name, category) VALUES (%s, %s) RETURNING id",
        (event.name, event.category),
    )
    new_id = cur.fetchone()["id"]
    conn.commit()
    cur.close()
    conn.close()
    return {"event_id": new_id, "status": "created"}
@app.get("/events/{event_id}/sub_events")
def list_sub_events(event_id: int):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT se.id, se.name, se.venue, se.max_participants,
               COUNT(r.id) AS registered_count
        FROM sub_events se
        LEFT JOIN registrations r ON r.sub_event_id = se.id
        WHERE se.event_id = %s
        GROUP BY se.id
        """,
        (event_id,),
    )
    results = cur.fetchall()
    cur.close()
    conn.close()
    return results
class SubEventCreate(BaseModel):
    name: str
    venue: str
    max_participants: int

@app.post("/events/{event_id}/sub_events")
def create_sub_event(event_id: int, sub_event: SubEventCreate):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO sub_events (event_id, name, venue, max_participants) VALUES (%s, %s, %s, %s) RETURNING id",
        (event_id, sub_event.name, sub_event.venue, sub_event.max_participants),
    )
    new_id = cur.fetchone()["id"]
    conn.commit()
    cur.close()
    conn.close()
    return {"sub_event_id": new_id, "status": "created"}
class ParticipantCreate(BaseModel):
    name: str
    usn: str

@app.post("/participants")
def create_participant(participant: ParticipantCreate):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO participants (name, usn) VALUES (%s, %s) RETURNING id",
        (participant.name, participant.usn),
    )
    new_id = cur.fetchone()["id"]
    conn.commit()
    cur.close()
    conn.close()
    return {"participant_id": new_id, "status": "created"}
class RegistrationCreate(BaseModel):
    participant_id: int
    idempotency_key: str

@app.post("/sub_events/{sub_event_id}/register")
def register(sub_event_id: int, reg: RegistrationCreate):
    conn = get_conn()
    cur = conn.cursor()

    try:
        # Check if this exact request was already processed before
        cur.execute(
            "SELECT id FROM registrations WHERE idempotency_key = %s",
            (reg.idempotency_key,),
        )
        existing = cur.fetchone()
        if existing:
            conn.rollback()
            cur.close()
            conn.close()
            return {"status": "registered", "note": "already processed (duplicate request)"}

        cur.execute(
            "SELECT max_participants FROM sub_events WHERE id = %s FOR UPDATE",
            (sub_event_id,),
        )
        row = cur.fetchone()
        max_allowed = row["max_participants"]

        cur.execute(
            "SELECT COUNT(*) as count FROM registrations WHERE sub_event_id = %s",
            (sub_event_id,),
        )
        current_count = cur.fetchone()["count"]

        if current_count >= max_allowed:
            conn.rollback()
            cur.close()
            conn.close()
            return {"status": "rejected", "reason": "full"}

        cur.execute(
            "INSERT INTO registrations (participant_id, sub_event_id, idempotency_key) VALUES (%s, %s, %s)",
            (reg.participant_id, sub_event_id, reg.idempotency_key),
        )
        conn.commit()
        cur.close()
        conn.close()
        return {"status": "registered"}

    except Exception as e:
        conn.rollback()
        cur.close()
        conn.close()
        return {"status": "error", "detail": str(e)}
app.mount("/", StaticFiles(directory="static", html=True), name="static")