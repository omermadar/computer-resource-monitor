"""Integration tests for Central Server REST, WebSocket, disconnect/reconnect, and overnight DB persistence."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
import httpx

from server.config import Settings
from server.main import create_app


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        db_path=tmp_path / "integration.db",
        poll_failure_threshold=2,
        http_connect_timeout=1.0,
        http_read_timeout=1.0,
        default_core_cpu_threshold=85.0,
        seed_computers=[],
    )


def test_end_to_end_polling_overnight_persistence_disconnect_and_ws(tmp_path: Path) -> None:
    agent_state = {
        "online": True,
        "cpu_total": 30.0,
        "cores": [40.0, 20.0],
        "proc_cpu": 15.0,
        "proc_ram": 80.0,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if not agent_state["online"]:
            raise httpx.ConnectError("Agent offline", request=request)
        if request.url.path == "/processes":
            return httpx.Response(
                200,
                json=[
                    {
                        "name": "stress-worker",
                        "exe": "/usr/local/bin/stress-worker",
                        "instance_count": 1,
                        "cpu_percent": agent_state["proc_cpu"],
                        "ram_mb": agent_state["proc_ram"],
                    }
                ],
            )
        return httpx.Response(
            200,
            json={
                "timestamp": "2026-12-16T10:00:00+00:00",
                "hostname": "linux-node-1",
                "os_type": "linux",
                "logical_cpu_count": 2,
                "cpu_total_percent": agent_state["cpu_total"],
                "cpu_per_core": agent_state["cores"],
                "ram_total_mb": 4096.0,
                "ram_used_mb": 1024.0,
                "ram_percent": 25.0,
                "processes": [
                    {
                        "pid": 4242,
                        "name": "stress-worker",
                        "exe": "/usr/local/bin/stress-worker",
                        "cmdline": "stress-worker --cores 1",
                        "cpu_percent": agent_state["proc_cpu"],
                        "ram_mb": agent_state["proc_ram"],
                        "ram_percent": 1.95,
                    }
                ],
            },
        )

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app = create_app(settings=_make_settings(tmp_path), http_client=mock_client)

    with TestClient(app) as client:
        # 1. Add computer via REST; auto-discovers OS & 2 logical cores.
        created = client.post(
            "/api/computers",
            json={
                "name": "Linux Node 1",
                "host": "127.0.0.1",
                "port": 8001,
                "poll_interval_sec": 60.0,
                "total_cpu_threshold": 80.0,
                "ram_threshold_percent": 80.0,
            },
        )
        assert created.status_code == 201
        comp = created.json()
        comp_id = comp["id"]
        assert comp["status"] == "connected"
        assert comp["os_type"] == "linux"
        assert comp["logical_cpu_count"] == 2
        assert comp["core_thresholds"] == [85.0, 85.0]

        # 2. Fetch available processes & add monitored process with CPU threshold 25%.
        avail = client.get(f"/api/computers/{comp_id}/available-processes")
        assert avail.status_code == 200
        assert avail.json()[0]["name"] == "stress-worker"

        proc_res = client.post(
            f"/api/computers/{comp_id}/processes",
            json={
                "match_type": "name",
                "match_value": "stress-worker",
                "cpu_threshold_percent": 25.0,
                "ram_threshold_mb": 200.0,
            },
        )
        assert proc_res.status_code == 201
        assert proc_res.json()["running"] is True

        # 3. "Dashboard closed overnight": 0 WebSocket clients connected while CPU & process spike.
        assert app.state.ws_manager.client_count == 0
        agent_state["cpu_total"] = 88.0
        agent_state["cores"] = [95.0, 81.0]
        agent_state["proc_cpu"] = 45.0

        import asyncio

        asyncio.run(app.state.poller.poll_once(comp_id))

        events = client.get(f"/api/events?computer_id={comp_id}").json()
        assert events["total"] == 3  # total_cpu, core_cpu:0, process_cpu
        assert all(item["status"] == "active" for item in events["items"])

        # 4. WebSocket connect receives snapshot containing active anomalies; recovery pushes update.
        with client.websocket_connect("/ws/live") as ws:
            snapshot = ws.receive_json()
            assert snapshot["type"] == "snapshot"
            assert len(snapshot["computers"][0]["active_anomalies"]) == 3

            agent_state["cpu_total"] = 20.0
            agent_state["cores"] = [25.0, 15.0]
            agent_state["proc_cpu"] = 10.0
            asyncio.run(app.state.poller.poll_once(comp_id))

            update = ws.receive_json()
            assert update["type"] == "computer_update"
            assert update["computer"]["active_anomalies"] == []

        # 5. Disconnect after 2 failed polls -> Disconnected; Agent recovers -> Connected.
        agent_state["online"] = False
        asyncio.run(app.state.poller.poll_once(comp_id))
        asyncio.run(app.state.poller.poll_once(comp_id))
        assert client.get(f"/api/computers/{comp_id}").json()["status"] == "disconnected"

        agent_state["online"] = True
        asyncio.run(app.state.poller.poll_once(comp_id))
        assert client.get(f"/api/computers/{comp_id}").json()["status"] == "connected"

        # 6. Validation guards & malformed event timestamp handling.
        blank_comp = client.post("/api/computers", json={"name": "   ", "host": "127.0.0.1", "port": 8001})
        assert blank_comp.status_code == 422

        bad_cores = client.put(f"/api/computers/{comp_id}", json={"core_thresholds": [80.0, 150.0]})
        assert bad_cores.status_code == 422

        bad_ts = client.get("/api/events?from_time=not-a-timestamp")
        assert bad_ts.status_code == 422


def test_offline_computer_reflects_added_process_rule(tmp_path: Path) -> None:
    def offline_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Agent offline", request=request)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(offline_handler))
    app = create_app(settings=_make_settings(tmp_path), http_client=mock_client)

    with TestClient(app) as client:
        comp = client.post(
            "/api/computers",
            json={"name": "Offline Box", "host": "192.168.1.99", "port": 8001},
        ).json()
        cid = comp["id"]

        added = client.post(
            f"/api/computers/{cid}/processes",
            json={"match_type": "name", "match_value": "worker.exe"},
        )
        assert added.status_code == 201
        fetched = client.get(f"/api/computers/{cid}").json()
        assert [p["match_value"] for p in fetched["monitored_processes"]] == ["worker.exe"]
