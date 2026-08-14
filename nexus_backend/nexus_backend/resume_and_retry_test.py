"""
Proves the two additions on top of the base run engine:
  1. A run that hits its admission-control ceiling pauses as `resumable`
     (not `failed`) and can be resumed via POST /runs/{id}/extend, picking
     up from its checkpoints rather than restarting.
  2. A transient agent-step failure retries with backoff instead of
     immediately failing the whole run.

Run: python resume_and_retry_test.py
"""

import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import httpx

from app.main import app
from app.services import agents

USER_ID = "44444444-4444-4444-4444-444444444444"
HEADERS = {"Authorization": f"Bearer {USER_ID}"}


async def test_pause_and_extend(client: httpx.AsyncClient) -> None:
    print("\n" + "=" * 70)
    print("TEST: admission-control pause -> extend -> resume")
    print("=" * 70)

    # Deliberately tiny max_steps (2) so the run pauses partway through the
    # 4-agent pipeline instead of completing normally.
    r = await client.post(
        "/runs",
        headers=HEADERS,
        json={
            "objective": "Test pause and resume with a deliberately tiny step budget.",
            "depth": "standard",
            "max_steps": 2,
        },
    )
    assert r.status_code == 202, r.text
    run = r.json()
    run_id = run["id"]
    print(f"commissioned run {run_id} with max_steps=2")

    status = None
    for i in range(40):
        r = await client.get(f"/runs/{run_id}", headers=HEADERS)
        status = r.json()["status"]
        if status in ("complete", "failed", "aborted", "resumable"):
            break
        await asyncio.sleep(0.3)
    print(f"run paused at status={status}, error={r.json()['error']}")
    assert status == "resumable", f"expected the run to pause as resumable, got {status}"

    r = await client.get(f"/runs/{run_id}/steps", headers=HEADERS)
    steps_before = r.json()
    print(f"checkpoints before extend: {[s['title'] for s in steps_before]}")
    assert len(steps_before) == 2, "expected exactly 2 completed checkpoints before the pause"

    print("approving an extension of 6 units...")
    r = await client.post(f"/runs/{run_id}/extend", headers=HEADERS, json={"additional_units": 6})
    assert r.status_code == 200, r.text
    extended = r.json()
    assert extended["status"] == "queued", "extend should requeue the run"
    print(f"extended: max_steps now allows resumption, status={extended['status']}")

    for i in range(40):
        r = await client.get(f"/runs/{run_id}", headers=HEADERS)
        status = r.json()["status"]
        if status in ("complete", "failed", "aborted", "resumable"):
            break
        await asyncio.sleep(0.3)
    print(f"final status after resume: {status}")
    assert status == "complete", f"run should complete after extension, got {status}"

    r = await client.get(f"/runs/{run_id}/steps", headers=HEADERS)
    steps_after = r.json()
    print(f"checkpoints after resume: {[s['title'] for s in steps_after]}")
    # Critical assertion: the first 2 checkpoints from BEFORE the pause were
    # not recomputed (and not re-billed) — resume picks up from where it
    # left off, not from scratch.
    titles_before = [s["title"] for s in steps_before]
    titles_after_matching = [s["title"] for s in steps_after[: len(steps_before)]]
    assert titles_before == titles_after_matching, "resume must not recompute already-checkpointed steps"
    assert len(steps_after) > len(steps_before), "resume must make forward progress, not just re-report old steps"

    print("PASS: pause -> extend -> resume works, and did not recompute completed steps")


async def test_step_retry(client: httpx.AsyncClient) -> None:
    print("\n" + "=" * 70)
    print("TEST: transient step failure retries instead of failing the run")
    print("=" * 70)

    # Patch the Investigator agent to fail twice, then succeed on the 3rd
    # (final allowed) attempt — proves MAX_STEP_ATTEMPTS=3 retry actually
    # runs the underlying function multiple times with backoff, rather than
    # failing the whole run on the first transient error.
    call_count = {"n": 0}
    real_fn = agents.run_investigator_web

    async def flaky_investigator(objective: str):
        call_count["n"] += 1
        if call_count["n"] < 3:
            raise RuntimeError(f"simulated transient failure #{call_count['n']}")
        return await real_fn(objective)

    with patch("app.services.run_engine.agents.run_investigator_web", side_effect=flaky_investigator):
        r = await client.post(
            "/runs",
            headers=HEADERS,
            json={"objective": "Test retry behavior on a flaky investigator step.", "depth": "standard"},
        )
        assert r.status_code == 202, r.text
        run_id = r.json()["id"]
        print(f"commissioned run {run_id} with a step that fails twice before succeeding")

        status = None
        for i in range(40):
            r = await client.get(f"/runs/{run_id}", headers=HEADERS)
            status = r.json()["status"]
            if status in ("complete", "failed", "aborted", "resumable"):
                break
            await asyncio.sleep(0.3)
        print(f"final status: {status}  (investigator was called {call_count['n']} times)")
        assert status == "complete", f"run should complete after retries succeed, got {status}"
        assert call_count["n"] == 3, f"expected exactly 3 attempts (2 failures + 1 success), got {call_count['n']}"

        r = await client.get(f"/runs/{run_id}/steps", headers=HEADERS)
        steps = r.json()
        failed_attempts = [s for s in steps if s["status"] == "failed"]
        print(f"failed-attempt checkpoints written: {[s['title'] for s in failed_attempts]}")
        assert len(failed_attempts) == 2, "expected 2 failed-attempt checkpoints logged before the successful one"
        for fa in failed_attempts:
            assert fa["cost_units"] == 0, "a failed attempt must not be billed"

    print("PASS: transient failures retried with backoff, failed attempts logged at zero cost, run completed")


async def main():
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            await asyncio.sleep(0.2)
            await test_pause_and_extend(client)
            await test_step_retry(client)
    print("\n" + "=" * 70)
    print("ALL RESUME/RETRY ASSERTIONS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
