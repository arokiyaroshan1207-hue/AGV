"""Automated verification suite for AGV-200 Secure Autonomous Delivery Robot."""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from backend.server import app, security_engine
from hardware.calculations import AGVDesignParams, compute_agv_metrics
from onboard.agv_agent import AGV200Agent
from onboard.kinematics import DifferentialKinematics, Pose2D
from onboard.navigation import ObstacleCircle, WarehouseNavigator
from onboard.parcel_reader import ParcelManifest, ParcelReadAutomation
from onboard.security import AGVSecurityEngine


def test_engineering_calculations_200kg() -> None:
    metrics = compute_agv_metrics(AGVDesignParams())
    assert metrics["mass_and_forces"]["gross_vehicle_weight_kg"] == 265.0
    assert metrics["drivetrain"]["peak_torque_safety_factor"] >= 2.0
    assert metrics["drivetrain"]["continuous_grade_safety_factor"] >= 1.2
    assert metrics["power_and_endurance"]["estimated_runtime_hours"] >= 8.0
    assert metrics["safety"]["emergency_stopping_distance_m"] < 1.0


def test_kinematics_inertia_ramp_and_wheels() -> None:
    kin = DifferentialKinematics()
    v_heavy, _ = kin.ramp_twist(1.5, 0.0, dt=0.5, payload_kg=200.0)
    assert 0.1 < v_heavy < 0.4  # Limited acceleration due to 200 kg inertia

    wheels = kin.twist_to_wheels(1.0, 0.0)
    assert abs(wheels.left_rpm - wheels.right_rpm) < 1e-6
    assert wheels.left_rpm > 90.0

    pose = Pose2D(0.0, 0.0, 0.0)
    kin.integrate_odometry(pose, 1.0, 0.0, 1.0)
    assert abs(pose.x - 1.0) < 1e-6


def test_astar_avoids_obstacle_and_lidar_detects() -> None:
    obs = [ObstacleCircle(x=4.0, y=0.0, radius=0.6)]
    nav = WarehouseNavigator(obstacles=obs)
    path = nav.plan_astar((0.0, 0.0), (8.0, 0.0))
    assert len(path) >= 5
    for px, py in path:
        assert not nav.is_blocked(px, py)

    scan = nav.simulate_lidar_scan(Pose2D(2.0, 0.0, 0.0), num_beams=36)
    assert min(scan) < 1.6  # Beam 0 hits obstacle at x=4.0 - 0.6 = 3.4 -> dist 1.4m


def test_security_hmac_aes_otp_and_replay_protection() -> None:
    sec = AGVSecurityEngine()
    env = sec.sign_envelope({"robot_id": "AGV-200-01", "v": 1.2}, nonce=1001)
    assert sec.verify_envelope(env) is True
    # Replay same nonce must fail
    assert sec.verify_envelope(env) is False

    # Tampered payload must fail
    tampered = sec.sign_envelope({"robot_id": "AGV-200-01", "v": 1.2}, nonce=1002)
    tampered["payload"]["v"] = 9.9
    assert sec.verify_envelope(tampered) is False

    # AES-256-GCM round trip
    blob = sec.encrypt_payload({"parcel": "PKG-200-A1", "weight_kg": 200.0})
    assert sec.decrypt_payload(blob) == {"parcel": "PKG-200-A1", "weight_kg": 200.0}

    # One-time OTP & NFC
    otp = sec.issue_delivery_otp("PKG-200-A1")
    assert sec.verify_delivery_otp("PKG-200-A1", otp) is True
    assert sec.verify_delivery_otp("PKG-200-A1", otp) is False  # Single-use enforced
    assert sec.verify_nfc_uid("04A23B91") is True
    assert sec.verify_nfc_uid("DEADBEEF") is False


def test_full_mission_simulation_offline() -> None:
    agent = AGV200Agent()
    frames = agent.run_mission_offline(goal=(10.0, 0.0))
    assert len(frames) > 20
    assert frames[0]["payload"]["payload_kg"] == 200.0
    assert frames[-1]["payload"]["state"] == "UNLOCKED_DELIVERY"
    assert frames[-1]["payload"]["payload_kg"] == 0.0
    assert all(agent.security.verify_envelope(f, enforce_monotonic_nonce=False) for f in frames)


def test_fastapi_iot_backend_endpoints() -> None:
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert client.get("/").status_code == 200

    # Reject forged telemetry
    bad_env = {"nonce": 999999, "payload": {"state": "HACKED"}, "hmac": "0" * 64}
    assert client.post("/api/telemetry", json=bad_env).status_code == 401

    # Issue OTP and authorize cargo unlock
    otp_res = client.post("/api/security/otp", json={"parcel_id": "PKG-TEST"}).json()
    assert client.post("/api/command", json={"action": "unlock", "parcel_id": "PKG-TEST", "otp": "000000"}).status_code == 403
    ok_res = client.post("/api/command", json={"action": "unlock", "parcel_id": "PKG-TEST", "otp": otp_res["otp"]})
    assert ok_res.status_code == 200
    assert ok_res.json()["security"]["locked"] is False

    # E-Stop command
    estop_res = client.post("/api/command", json={"action": "estop"})
    assert estop_res.status_code == 200
    assert estop_res.json()["state"] == "ESTOP_FAULT"


def test_parcel_read_automation_qr_nfc_and_weight(tmp_path: Path) -> None:
    reader = ParcelReadAutomation()
    manifest = ParcelManifest("PKG-200-A1", "DOCK-B4", 200.0, "04A23B91")
    qr_file = tmp_path / "parcel.png"
    reader.create_signed_qr(manifest, qr_file)
    decoded = reader.decode_qr_image(qr_file)

    ok = reader.verify_parcel_load(decoded, measured_weight_kg=199.2, scanned_nfc_uid="04A23B91")
    assert ok.valid is True
    assert ok.hmac_verified is True

    bad_weight = reader.verify_parcel_load(decoded, measured_weight_kg=185.0, scanned_nfc_uid="04A23B91")
    assert bad_weight.valid is False

    bad_nfc = reader.verify_parcel_load(decoded, measured_weight_kg=200.0, scanned_nfc_uid="DEADBEEF")
    assert bad_nfc.valid is False


def test_websocket_telemetry_and_dashboard_broadcast() -> None:
    client = TestClient(app)
    with client.websocket_connect("/ws/dashboard") as dash_ws:
        initial = dash_ws.receive_json()
        assert initial["robot_id"] == "AGV-200-01"

        with client.websocket_connect("/ws/agv") as agv_ws:
            payload = {
                "step": 42,
                "robot_id": "AGV-200-01",
                "state": "NAVIGATING",
                "pose": {"x": 2.5, "y": 0.4, "theta": 0.1},
                "velocity": {"linear_mps": 1.25, "angular_rps": 0.05},
                "payload_kg": 200.0,
                "battery": {"voltage_v": 51.1, "soc_pct": 95.5, "current_a": 9.8},
                "security": {"locked": True, "estop": False, "tamper": False},
            }
            env = security_engine.sign_envelope(payload, nonce=9999999999999)
            agv_ws.send_json(env)
            ack = agv_ws.receive_json()
            assert ack["ack"] is True

        pushed = dash_ws.receive_json()
        assert pushed["step"] == 42
        assert pushed["hmac_verified"] is True
        assert pushed["payload_kg"] == 200.0
