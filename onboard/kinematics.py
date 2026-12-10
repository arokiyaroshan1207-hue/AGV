"""Differential-drive kinematics & inertia-aware motion controller for AGV-200."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class Pose2D:
    x: float = 0.0
    y: float = 0.0
    theta: float = 0.0  # radians

    def normalize(self) -> None:
        self.theta = math.atan2(math.sin(self.theta), math.cos(self.theta))


@dataclass
class WheelCommand:
    left_mps: float
    right_mps: float
    left_rpm: float
    right_rpm: float


class DifferentialKinematics:
    """Differential-drive kinematics with 200 kg payload inertia acceleration limiting."""

    def __init__(
        self,
        wheel_radius_m: float = 0.10,
        wheel_base_m: float = 0.64,
        max_linear_mps: float = 1.50,
        max_angular_rps: float = 1.20,
        base_accel_mps2: float = 0.65,
    ) -> None:
        self.wheel_radius_m = wheel_radius_m
        self.wheel_base_m = wheel_base_m
        self.max_linear_mps = max_linear_mps
        self.max_angular_rps = max_angular_rps
        self.base_accel_mps2 = base_accel_mps2
        self._current_v = 0.0
        self._current_w = 0.0

    def effective_accel_limit(self, payload_kg: float) -> float:
        """Scale acceleration limit smoothly by gross mass (65 kg chassis + payload)."""
        gross_ratio = 65.0 / max(65.0, 65.0 + payload_kg)
        return max(0.30, self.base_accel_mps2 * (0.55 + 0.45 * gross_ratio))

    def ramp_twist(self, target_v: float, target_w: float, dt: float, payload_kg: float = 200.0) -> tuple[float, float]:
        target_v = max(-self.max_linear_mps, min(self.max_linear_mps, target_v))
        target_w = max(-self.max_angular_rps, min(self.max_angular_rps, target_w))
        max_dv = self.effective_accel_limit(payload_kg) * dt
        max_dw = 1.8 * dt

        dv = max(-max_dv, min(max_dv, target_v - self._current_v))
        dw = max(-max_dw, min(max_dw, target_w - self._current_w))
        self._current_v += dv
        self._current_w += dw
        return self._current_v, self._current_w

    def stop_immediate(self) -> None:
        self._current_v = 0.0
        self._current_w = 0.0

    def twist_to_wheels(self, linear_mps: float, angular_rps: float) -> WheelCommand:
        v_left = linear_mps - (angular_rps * self.wheel_base_m * 0.5)
        v_right = linear_mps + (angular_rps * self.wheel_base_m * 0.5)
        circ = 2.0 * math.pi * self.wheel_radius_m
        return WheelCommand(
            left_mps=v_left,
            right_mps=v_right,
            left_rpm=(v_left / circ) * 60.0,
            right_rpm=(v_right / circ) * 60.0,
        )

    def integrate_odometry(self, pose: Pose2D, linear_mps: float, angular_rps: float, dt: float) -> Pose2D:
        mid_theta = pose.theta + 0.5 * angular_rps * dt
        pose.x += linear_mps * math.cos(mid_theta) * dt
        pose.y += linear_mps * math.sin(mid_theta) * dt
        pose.theta += angular_rps * dt
        pose.normalize()
        return pose
