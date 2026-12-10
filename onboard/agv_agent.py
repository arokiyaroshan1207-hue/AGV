"""Onboard Autonomous AGV-200 Runtime Agent (Simulation & Live Telemetry Streamer)."""

from __future__ import annotations

import asyncio
import json
import math
import time
from pathlib import Path
from typing import List, Optional, Tuple

import websockets

from onboard.kinematics import DifferentialKinematics, Pose2D
from onboard.navigation import ObstacleCircle, WarehouseNavigator
from onboard.security import AGVSecurityEngine


class AGV200Agent:
    """Simulates/runs full 200 kg delivery missions with signed telemetry output."""

    def __init__(
        self,
        robot_id: str = "AGV-200-01",
        payload_kg: float = 200.0,
        security: Optional[AGVSecurityEngine] = None,
    ) -> None:
        self.robot_id = robot_id
        self.payload_kg = payload_kg
        self.security = security or AGVSecurityEngine()
        self.kinematics = DifferentialKinematics()
        self.pose = Pose2D(x=0.0, y=0.0, theta=0.0)
        self.obstacles = [
            ObstacleCircle(x=4.0, y=0.1, radius=0.55),
            ObstacleCircle(x=7.8, y=-1.2, radius=0.60),
        ]
        self.navigator = WarehouseNavigator(obstacles=self.obstacles)
        self.battery_v = 51.4
        self.battery_soc = 96.0
        self.locked = True
        self.estop = False
        self.tamper_alarm = False
        self.state = "IDLE"
        self.motor_temp_c = 34.5
        self._nonce = int(time.time() * 1000)

    def _next_nonce(self) -> int:
        self._nonce += 1
        return self._nonce

    def run_mission_offline(
        self,
        goal: Tuple[float, float] = (10.0, 0.0),
        dt: float = 0.2,
        max_steps: int = 240,
    ) -> List[dict]:
        """Execute a complete autonomous 200 kg delivery mission & return signed telemetry."""
        path = self.navigator.plan_astar((self.pose.x, self.pose.y), goal)
        wp_idx = 1 if len(path) > 1 else 0
        records: List[dict] = []
        self.state = "NAVIGATING"

        for step in range(max_steps):
            lidar = self.navigator.simulate_lidar_scan(self.pose, num_beams=36)
            front_sector = lidar[:4] + lidar[-4:]
            min_front = min(front_sector)

            wp = path[wp_idx]
            dist_wp = math.hypot(wp[0] - self.pose.x, wp[1] - self.pose.y)
            if dist_wp < 0.45 and wp_idx < len(path) - 1:
                wp_idx += 1
                wp = path[wp_idx]

            dist_goal = math.hypot(goal[0] - self.pose.x, goal[1] - self.pose.y)
            if dist_goal < 0.35:
                v_cmd, w_cmd = 0.0, 0.0
                self.kinematics.stop_immediate()
                self.state = "ARRIVED_LOCKED"
            else:
                v_cmd, w_cmd = self.navigator.compute_pursuit_twist(self.pose, wp, min_front)

            v, w = self.kinematics.ramp_twist(v_cmd, w_cmd, dt, self.payload_kg)
            self.kinematics.integrate_odometry(self.pose, v, w, dt)
            wheels = self.kinematics.twist_to_wheels(v, w)

            # Power & thermal model for 265 kg GVW
            bus_current = 1.6 + abs(v) * 6.8 + abs(w) * 2.1
            self.battery_soc = max(0.0, self.battery_soc - (bus_current * dt / (60.0 * 3600.0)) * 100.0)
            self.battery_v = 46.0 + 5.6 * (self.battery_soc / 100.0)
            self.motor_temp_c = min(75.0, self.motor_temp_c + 0.015 * abs(v))

            telem = {
                "step": step,
                "timestamp": round(time.time(), 3),
                "robot_id": self.robot_id,
                "state": self.state,
                "pose": {"x": round(self.pose.x, 3), "y": round(self.pose.y, 3), "theta": round(self.pose.theta, 3)},
                "velocity": {"linear_mps": round(v, 3), "angular_rps": round(w, 3)},
                "wheels": {"left_rpm": round(wheels.left_rpm, 1), "right_rpm": round(wheels.right_rpm, 1)},
                "payload_kg": round(self.payload_kg, 1),
                "battery": {"voltage_v": round(self.battery_v, 2), "soc_pct": round(self.battery_soc, 2), "current_a": round(bus_current, 2)},
                "motor_temp_c": round(self.motor_temp_c, 1),
                "lidar_min_m": round(min_front, 2),
                "lidar_scan": lidar,
                "security": {"locked": self.locked, "estop": self.estop, "tamper": self.tamper_alarm},
                "gps": {"lat": round(12.97160 + self.pose.y * 9e-6, 6), "lon": round(77.59460 + self.pose.x * 9e-6, 6)},
                "waypoint": {"x": round(wp[0], 2), "y": round(wp[1], 2), "goal_dist_m": round(dist_goal, 2)},
                "path": [[round(px, 2), round(py, 2)] for px, py in path],
            }
            records.append(self.security.sign_envelope(telem, nonce=self._next_nonce()))
            if self.state == "ARRIVED_LOCKED" and abs(v) < 0.01:
                break

        # Simulate secure OTP delivery unlock & unload at destination
        otp = self.security.issue_delivery_otp("PKG-200-A1")
        if self.security.verify_delivery_otp("PKG-200-A1", otp):
            self.locked = False
            self.state = "UNLOCKED_DELIVERY"
            self.payload_kg = 0.0
            final_telem = dict(records[-1]["payload"])
            final_telem["step"] = len(records)
            final_telem["state"] = self.state
            final_telem["payload_kg"] = 0.0
            final_telem["security"] = {"locked": False, "estop": False, "tamper": False, "unlock_method": "OTP+HMAC"}
            records.append(self.security.sign_envelope(final_telem, nonce=self._next_nonce()))

        return records

    async def stream_to_server(self, ws_url: str = "ws://127.0.0.1:8000/ws/agv") -> None:
        """Stream live signed telemetry frames to the FastAPI IoT backend."""
        frames = self.run_mission_offline()
        async with websockets.connect(ws_url) as ws:
            for env in frames:
                await ws.send(json.dumps(env))
                await asyncio.sleep(0.15)


def export_sample_mission() -> Path:
    repo_root = Path(__file__).resolve().parent.parent
    out_dir = repo_root / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    agent = AGV200Agent()
    frames = agent.run_mission_offline()

    jsonl_path = out_dir / "mission_telemetry_sample.jsonl"
    jsonl_path.write_text("\n".join(json.dumps(f) for f in frames) + "\n", encoding="utf-8")

    summary = {
        "robot_id": agent.robot_id,
        "total_frames": len(frames),
        "initial_payload_kg": 200.0,
        "final_payload_kg": frames[-1]["payload"]["payload_kg"],
        "final_state": frames[-1]["payload"]["state"],
        "final_pose": frames[-1]["payload"]["pose"],
        "battery_soc_end_pct": frames[-1]["payload"]["battery"]["soc_pct"],
        "all_hmac_verified": all(agent.security.verify_envelope(f, enforce_monotonic_nonce=False) for f in frames),
    }
    (out_dir / "mission_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return jsonl_path


if __name__ == "__main__":
    p = export_sample_mission()
    print(f"Exported sample signed telemetry mission to {p}")
