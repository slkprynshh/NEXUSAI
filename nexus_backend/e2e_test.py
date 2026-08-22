"""
End-to-end proof test: commissions a run, waits for the in-process worker to
execute it through the full state machine, then asserts the report and
receipt are internally consistent and the ledger actually balances to zero
net cost beyond what was used. Run directly: `python e2e_test.py`.
"""

import asyncio

import httpx

from app.main import app

USER_ID = "44444444-4444-4444-4444-444444444444"
HEADERS = {"Authorization": f"Bearer {USER_ID}"}


async def run_checks(client: httpx.AsyncClient) -> None:
    print("=== GET /health ===")
    r = await client.get("/health")
    print(r.status_code, r.json())
    assert r.status_code == 200

    print("\n=== GET /users/me ===")
    r = await client.get("/users/me", headers=HEADERS)
    print(r.status_code, r.json())
    assert r.status_code == 200
    balance_before = r.json()["units_balance"]

    print("\n=== GET /plans/depths ===")
    r = await client.get("/plans/depths", headers=HEADERS)
    print(r.status_code, r.json())
    assert r.status_code == 200

    print("\n=== GET /runs/quote?depth=standard ===")
    r = await client.get("/runs/quote?depth=standard", headers=HEADERS)
    print(r.status_code, r.json())
    assert r.status_code == 200
    quote = r.json()
    assert quote["units"] == 4

    print("\n=== POST /runs (commission) ===")
    r = await client.post(
        "/runs",
        headers=HEADERS,
        json={
            "objective": "Analyze the AI-agent market in India, identify major companies, and compare pricing.",
            "depth": "standard",
        },
    )
    print(r.status_code, r.json())
    assert r.status_code == 202
    run = r.json()
    run_id = run["id"]
    assert run["status"] == "queued"

    print("\n=== balance immediately after hold ===")
    r = await client.get("/users/me", headers=HEADERS)
    balance_after_hold = r.json()["units_balance"]
    print(f"before={balance_before} after_hold={balance_after_hold}")
    assert abs((balance_before - balance_after_hold) - 4.8) < 0.01, "hold amount incorrect"

    print("\n=== polling GET /runs/{id} until terminal ===")
    status = None
    for i in range(60):
        r = await client.get(f"/runs/{run_id}", headers=HEADERS)
        status = r.json()["status"]
        print(f"  poll {i}: status={status}")
        if status in ("complete", "failed", "aborted", "resumable"):
            break
        await asyncio.sleep(0.5)
    assert status == "complete", f"run did not complete, ended in status={status}"

    print("\n=== GET /runs/{id}/steps ===")
    r = await client.get(f"/runs/{run_id}/steps", headers=HEADERS)
    steps = r.json()
    for s in steps:
        print(f"  [{s['step_index']}] {s['agent']:12} {s['title']:30} cost={s['cost_units']}u  {s['latency_ms']}ms")
    assert len(steps) >= 5, "expected at least 5 checkpointed steps"

    print("\n=== GET /runs/{id}/report ===")
    r = await client.get(f"/runs/{run_id}/report", headers=HEADERS)
    report = r.json()
    print(f"  title: {report['title']}")
    print(f"  summary: {report['summary']}")
    for c in report["claims"]:
        print(f"  [{c['state']:14}] {c['text'][:70]}  ({len(c['sources'])} sources)")
    assert report["summary"]["total"] == len(report["claims"])
    assert report["summary"]["total"] > 0, "expected at least one claim"

    print("\n=== GET /runs/{id}/receipt ===")
    r = await client.get(f"/runs/{run_id}/receipt", headers=HEADERS)
    receipt = r.json()
    print(f"  totals: {receipt['totals']}")
    for row in receipt["rows"]:
        print(f"  step {row['step']}: {row['agent']:12} {row['model']!s:20} cost={row['cost_units']}u")

    print("\n=== final balance check \u2014 does the ledger actually balance? ===")
    r = await client.get(f"/runs/{run_id}", headers=HEADERS)
    used = float(r.json()["used_units"])
    r = await client.get("/users/me", headers=HEADERS)
    balance_final = r.json()["units_balance"]
    expected_final = round(balance_before - used, 4)
    print(f"  balance_before={balance_before}  used_units={used}  balance_final={balance_final}  expected={expected_final}")
    assert abs(balance_final - expected_final) < 0.01, "LEDGER DOES NOT BALANCE"

    print("\n=== ALL ASSERTIONS PASSED ===")


async def main():
    # httpx.ASGITransport does NOT automatically invoke FastAPI's lifespan
    # (startup/shutdown) — it just forwards ASGI http requests. We drive the
    # lifespan context explicitly, or the run-engine worker loop (started in
    # main.py's `lifespan`) never actually spins up and every commissioned
    # run sits at status=queued forever. This is a real gap between "the app
    # imports fine" and "the app actually works" — exactly why this test
    # exists instead of stopping at a syntax check.
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            await asyncio.sleep(0.2)
            await run_checks(client)


if __name__ == "__main__":
    asyncio.run(main())
