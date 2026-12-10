"""FastAPI + WebSocket IoT Command Center Backend for AGV-200.

Features:
- HMAC-SHA256 telemetry ingestion & anti-tamper verification (/ws/agv, /api/telemetry)
- Live WebSocket broadcast to dashboard clients (/ws/dashboard)
- Secure OTP issuance & verification for 200 kg cargo unlock (/api/security/*)
- Built-in live digital-twin mission simulator (/api/sim/start)
- Audit log persistence to outputs/iot_audit_log.jsonl
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from onboard.agv_agent import AGV200Agent
from onboard.security import AGVSecurityEngine

REPO_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = REPO_ROOT / "dashboard"
AUDIT_LOG_PATH = REPO_ROOT / "outputs" / "iot_audit_log.jsonl"

app = FastAPI(title="AGV-200 Secure IoT Monitoring Server", version="1.0.0")

security_engine = AGVSecurityEngine()
dashboard_clients: Set[WebSocket] = set()
latest_telemetry: Dict[str, Any] = {
    "robot_id": "AGV-200-01",
    "state": "IDLE",
    "pose": {"x": 0.0, "y": 0.0, "theta": 0.0},
    "velocity": {"linear_mps": 0.0, "angular_rps": 0.0},
    "wheels": {"left_rpm": 0.0, "right_rpm": 0.0},
    "payload_kg": 200.0,
    "battery": {"voltage_v": 51.4, "soc_pct": 96.0, "current_a": 1.6},
    "motor_temp_c": 34.5,
    "lidar_min_m": 4.2,
    "lidar_scan": [4.5] * 36,
    "security": {"locked": True, "estop": False, "tamper": False},
    "gps": {"lat": 12.97160, "lon": 77.59460},
    "hmac_verified": True,
}
telemetry_history: List[Dict[str, Any]] = []
sim_task: Optional[asyncio.Task] = None


class CommandRequest(BaseModel):
    action: str  # "estop" | "reset_estop" | "lock" | "unlock"
    parcel_id: str = "PKG-200-A1"
    otp: Optional[str] = None
    nfc_uid: Optional[str] = None


class OTPRequest(BaseModel):
    parcel_id: str = "PKG-200-A1"
    ttl_seconds: int = 600


def _append_audit(event_type: str, details: dict) -> None:
    AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    entry = {"ts": round(time.time(), 3), "event": event_type, "details": details}
    with AUDIT_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


async def _broadcast_to_dashboards(data: dict) -> None:
    dead: List[WebSocket] = []
    msg = json.dumps(data)
    for ws in list(dashboard_clients):
        try:
            await ws.send_text(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        dashboard_clients.discard(ws)


async def _ingest_signed_envelope(envelope: dict, enforce_nonce: bool = True) -> dict:
    verified = security_engine.verify_envelope(envelope, enforce_monotonic_nonce=enforce_nonce)
    if not verified:
        _append_audit("HMAC_REJECTED", {"nonce": envelope.get("nonce")})
        raise HTTPException(status_code=401, detail="Invalid HMAC signature or replayed nonce")

    payload = dict(envelope["payload"])
    payload["hmac_verified"] = True
    latest_telemetry.clear()
    latest_telemetry.update(payload)
    telemetry_history.append(payload)
    if len(telemetry_history) > 300:
        del telemetry_history[0]
    await _broadcast_to_dashboards(payload)
    return payload


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "robot_id": latest_telemetry.get("robot_id"), "hmac_active": True}


@app.get("/api/telemetry")
def get_telemetry() -> dict:
    return {"latest": latest_telemetry, "history_count": len(telemetry_history)}


@app.post("/api/telemetry")
async def post_telemetry(envelope: dict) -> dict:
    payload = await _ingest_signed_envelope(envelope, enforce_nonce=True)
    return {"accepted": True, "step": payload.get("step"), "state": payload.get("state")}


@app.post("/api/security/otp")
def create_otp(req: OTPRequest) -> dict:
    otp = security_engine.issue_delivery_otp(req.parcel_id, ttl_seconds=req.ttl_seconds)
    _append_audit("OTP_ISSUED", {"parcel_id": req.parcel_id, "ttl": req.ttl_seconds})
    return {"parcel_id": req.parcel_id, "otp": otp, "ttl_seconds": req.ttl_seconds}


@app.post("/api/command")
async def send_command(cmd: CommandRequest) -> dict:
    if cmd.action == "estop":
        latest_telemetry["state"] = "ESTOP_FAULT"
        latest_telemetry["velocity"] = {"linear_mps": 0.0, "angular_rps": 0.0}
        latest_telemetry.setdefault("security", {})["estop"] = True
        _append_audit("ESTOP_TRIGGERED", {"source": "dashboard"})
    elif cmd.action == "reset_estop":
        latest_telemetry["state"] = "IDLE"
        latest_telemetry.setdefault("security", {})["estop"] = False
        _append_audit("ESTOP_RESET", {"source": "dashboard"})
    elif cmd.action == "lock":
        latest_telemetry.setdefault("security", {})["locked"] = True
        latest_telemetry["state"] = "IDLE"
        _append_audit("CARGO_LOCKED", {"parcel_id": cmd.parcel_id})
    elif cmd.action == "unlock":
        otp_ok = bool(cmd.otp and security_engine.verify_delivery_otp(cmd.parcel_id, cmd.otp))
        nfc_ok = bool(cmd.nfc_uid and security_engine.verify_nfc_uid(cmd.nfc_uid))
        if not (otp_ok or nfc_ok):
            _append_audit("UNLOCK_DENIED", {"parcel_id": cmd.parcel_id})
            raise HTTPException(status_code=403, detail="Invalid OTP or unauthorized NFC UID")
        latest_telemetry.setdefault("security", {})["locked"] = False
        latest_telemetry["state"] = "UNLOCKED_DELIVERY"
        _append_audit("UNLOCK_AUTHORIZED", {"parcel_id": cmd.parcel_id, "method": "NFC" if nfc_ok else "OTP"})
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported command action: {cmd.action}")

    await _broadcast_to_dashboards(latest_telemetry)
    return {"ok": True, "state": latest_telemetry["state"], "security": latest_telemetry["security"]}


async def _run_sim_loop() -> None:
    agent = AGV200Agent(security=security_engine)
    frames = agent.run_mission_offline()
    for env in frames:
        if latest_telemetry.get("security", {}).get("estop"):
            await asyncio.sleep(0.25)
            continue
        await _ingest_signed_envelope(env, enforce_nonce=False)
        await asyncio.sleep(0.18)


@app.post("/api/sim/start")
async def start_simulation() -> dict:
    global sim_task
    if sim_task and not sim_task.done():
        sim_task.cancel()
    latest_telemetry.setdefault("security", {})["estop"] = False
    sim_task = asyncio.create_task(_run_sim_loop())
    _append_audit("SIMULATION_STARTED", {"robot_id": "AGV-200-01"})
    return {"started": True}


@app.websocket("/ws/agv")
async def ws_agv_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            env = json.loads(raw)
            try:
                await _ingest_signed_envelope(env, enforce_nonce=True)
                await websocket.send_text(json.dumps({"ack": True}))
            except HTTPException as exc:
                await websocket.send_text(json.dumps({"ack": False, "error": exc.detail}))
    except WebSocketDisconnect:
        pass


@app.websocket("/ws/dashboard")
async def ws_dashboard_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    dashboard_clients.add(websocket)
    await websocket.send_text(json.dumps(latest_telemetry))
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        dashboard_clients.discard(websocket)


if DASHBOARD_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(DASHBOARD_DIR)), name="static")


@app.get("/")
def serve_dashboard() -> FileResponse:
    return FileResponse(str(DASHBOARD_DIR / "index.html"))


@app.get("/styles.css")
def serve_styles() -> FileResponse:
    return FileResponse(str(DASHBOARD_DIR / "styles.css"))


@app.get("/app.js")
def serve_app_js() -> FileResponse:
    return FileResponse(str(DASHBOARD_DIR / "app.js"))
