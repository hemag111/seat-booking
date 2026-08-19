# Annual Tech Fest — Registration System

A sub-event registration API (FastAPI + PostgreSQL) built to solve a real
concurrency problem: preventing overbooking when many people try to
register for a limited-capacity sub-event at the same time.

**Live demo:** https://seat-booking-cbjp.onrender.com
**API docs:** https://seat-booking-cbjp.onrender.com/docs

## The problem

A naive "check capacity, then insert" registration flow has a race
condition: under concurrent requests, multiple requests can all read
the current registration count *before* any of them writes back,
letting all of them pass the capacity check — resulting in overbooking.

## Proof

Using a custom async load-testing script (`test_concurrency.py`)
firing 20 simultaneous registration requests at a sub-event with
`max_participants = 2`:

| | Before fix | After fix |
|---|---|---|
| Concurrent requests | 20 | 20 |
| Capacity | 2 | 2 |
| Successful registrations | 20 (overbooked) | 2 (correct) |

## The fix

`SELECT ... FOR UPDATE` — a row-level lock on the sub-event row inside
the registration transaction. Concurrent requests targeting the same
sub-event are serialized by Postgres at the lock, so the
check-then-insert sequence becomes effectively atomic per row.

## Idempotency

If a client's network drops after a registration succeeds but before
the response arrives, a naive retry could create a duplicate
registration. Each registration request carries a client-generated
`idempotency_key`; the server checks for an existing registration
with that key before processing, and returns the original result on
a repeat instead of inserting again.

## Stack

- **Backend:** FastAPI (Python)
- **Database:** PostgreSQL (Supabase)
- **Frontend:** Plain HTML/CSS/JS — live capacity bars, real-time
  connection status, activity log
- **Deployment:** Render (API), Supabase (database)
- **Testing:** Custom async concurrency test using `httpx` + `asyncio`

## Schema

- `events` — top-level event (e.g. "Annual Tech Fest")
- `sub_events` — individual activities under an event, each with a
  `max_participants` capacity
- `participants` — registrants (name, USN)
- `registrations` — links a participant to a sub-event, with a
  `UNIQUE(participant_id, sub_event_id)` constraint and an
  `idempotency_key` for safe retries

## Running locally

python -m venv venv
venv\Scripts\activate # Windows
pip install -r requirements.txt


Create a `.env` file:

DATABASE_URL=postgresql://...your Supabase connection string...


Run:

uvicorn main:app --reload


## Testing the concurrency fix

python test_concurrency.py

Fires 20 concurrent registration requests at a test sub-event and
reports how many succeeded vs. were correctly rejected.
