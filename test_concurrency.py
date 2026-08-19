import time
import asyncio
import httpx

BASE_URL = "https://seat-booking-cbjp.onrender.com"
SUB_EVENT_ID = 6# change this to your fresh, empty sub_event's id
NUM_REQUESTS = 20


async def create_participant(client, i):
    unique_suffix = int(time.time() * 1000) + i
    res = await client.post(
        f"{BASE_URL}/participants",
        json={"name": f"racer_{i}", "usn": f"RACE{unique_suffix}"},
    )
    print(res.status_code, res.json())  # ADD THIS LINE temporarily
    return res.json()["participant_id"]

async def attempt_register(client, participant_id):
    res = await client.post(
        f"{BASE_URL}/sub_events/{SUB_EVENT_ID}/register",
        json={"participant_id": participant_id},
    )
    return res.json()


async def main():
    async with httpx.AsyncClient(timeout=30.0) as client:
        print(f"Creating {NUM_REQUESTS} test participants...")
        participant_ids = []
        for i in range(NUM_REQUESTS):
            pid = await create_participant(client, i)
            participant_ids.append(pid)
        print(f"Created participant ids: {participant_ids}")

        print(f"\nFiring {NUM_REQUESTS} concurrent registration attempts...")
        tasks = [attempt_register(client, pid) for pid in participant_ids]
        results = await asyncio.gather(*tasks)

        registered = sum(1 for r in results if r.get("status") == "registered")
        rejected = sum(1 for r in results if r.get("status") == "rejected")

        print(f"\nRegistered: {registered}")
        print(f"Rejected (full): {rejected}")
        print(f"\nAll results: {results}")


if __name__ == "__main__":
    asyncio.run(main())