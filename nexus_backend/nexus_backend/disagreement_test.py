"""
Proves the Disagreement Rate endpoint: commissions two runs against the same
Workspace, then checks that GET /workspaces/{id}/disagreement correctly
aggregates conflicting-claim rate across both runs' history.

Run: python disagreement_test.py
"""

import asyncio

import httpx

from app.main import app

USER_ID = "44444444-4444-4444-4444-444444444444"
HEADERS = {"Authorization": f"Bearer {USER_ID}"}


async def wait_for_terminal(client: httpx.AsyncClient, run_id: str) -> str:
    status = None
    for _ in range(40):
        r = await client.get(f"/runs/{run_id}", headers=HEADERS)
        status = r.json()["status"]
        if status in ("complete", "failed", "aborted", "resumable"):
            break
        await asyncio.sleep(0.3)
    return status


async def main():
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            await asyncio.sleep(0.2)

            print("=== creating a workspace ===")
            r = await client.post("/workspaces", headers=HEADERS, json={"name": "Disagreement Test Workspace"})
            assert r.status_code == 200, r.text
            workspace_id = r.json()["id"]
            print(f"workspace: {workspace_id}")

            print("\n=== commissioning 2 runs against this workspace ===")
            run_ids = []
            for i in range(2):
                r = await client.post(
                    "/runs",
                    headers=HEADERS,
                    json={
                        "objective": f"Disagreement test run #{i+1} — evaluate a market with conflicting sources.",
                        "depth": "standard",
                        "workspace_id": workspace_id,
                    },
                )
                assert r.status_code == 202, r.text
                run_id = r.json()["id"]
                status = await wait_for_terminal(client, run_id)
                print(f"  run {i+1} ({run_id}): {status}")
                assert status == "complete"
                run_ids.append(run_id)

            print("\n=== GET /workspaces/{id}/disagreement ===")
            r = await client.get(f"/workspaces/{workspace_id}/disagreement", headers=HEADERS)
            assert r.status_code == 200, r.text
            data = r.json()
            print(f"  overall: {data['total_claims']} claims, {data['conflicting_claims']} conflicting, rate={data['rate']}")
            for rr in data["recent_runs"]:
                print(f"  run {rr['run_id']}: {rr['conflicting_claims']}/{rr['total_claims']} conflicting (rate={rr['rate']})")

            # The exact claim-state distribution depends on lexical overlap
            # between each objective's extracted claims and the mock search
            # corpus (see services/retrieval.py claim_supported_by) — not
            # worth hard-coding. What actually matters, and what this test
            # verifies, is that the endpoint's AGGREGATION is arithmetically
            # correct: overall totals must equal the sum of the per-run
            # breakdown, and each rate must equal conflicting/total exactly.
            assert data["total_claims"] == 6, f"expected 3 claims x 2 runs = 6, got {data['total_claims']}"
            assert len(data["recent_runs"]) == 2, "expected both runs in the recent_runs breakdown"

            sum_total = sum(rr["total_claims"] for rr in data["recent_runs"])
            sum_conflicting = sum(rr["conflicting_claims"] for rr in data["recent_runs"])
            assert sum_total == data["total_claims"], "per-run totals must sum to the workspace overall total"
            assert sum_conflicting == data["conflicting_claims"], "per-run conflicting counts must sum to the overall count"

            if data["total_claims"] > 0:
                expected_rate = round(data["conflicting_claims"] / data["total_claims"], 4)
                assert abs(data["rate"] - expected_rate) < 0.001, "overall rate must equal conflicting/total"

            for rr in data["recent_runs"]:
                if rr["total_claims"] > 0:
                    expected = round(rr["conflicting_claims"] / rr["total_claims"], 4)
                    assert abs(rr["rate"] - expected) < 0.001, f"per-run rate must equal conflicting/total for {rr['run_id']}"

            print("\nPASS: Disagreement Rate correctly aggregates across a Workspace's run history")


if __name__ == "__main__":
    asyncio.run(main())
