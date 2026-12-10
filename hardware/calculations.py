"""Engineering calculations for the 200 kg Secure Autonomous Delivery Robot (AGV).

Computes mechanical, drivetrain, battery, braking, and structural sizing metrics
and exports verified results to outputs/engineering_calculations.{json,txt}.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

GRAVITY = 9.81  # m/s^2


@dataclass(frozen=True)
class AGVDesignParams:
    payload_mass_kg: float = 200.0
    chassis_mass_kg: float = 65.0
    wheel_radius_m: float = 0.10  # 200 mm diameter heavy-duty PU wheel
    wheel_base_m: float = 0.64  # track width between left/right drive wheels
    max_speed_mps: float = 1.5  # 5.4 km/h indoor/campus safe speed
    target_accel_mps2: float = 0.5
    max_incline_deg: float = 6.0  # ADA / industrial ramp (~10.5% grade)
    rolling_coeff: float = 0.025  # polyurethane on concrete/epoxy
    drivetrain_efficiency: float = 0.85
    num_drive_wheels: int = 2
    motor_rated_power_w: float = 800.0  # per motor (2x 800W = 1600W continuous)
    motor_peak_torque_nm: float = 60.0  # per wheel after gearbox
    motor_continuous_torque_nm: float = 25.0  # per wheel after gearbox
    battery_voltage_v: float = 48.0
    battery_capacity_ah: float = 60.0  # 2.88 kWh LiFePO4
    usable_soc_fraction: float = 0.85
    auxiliary_power_w: float = 75.0  # Jetson + LiDAR + LTE/GPS + ESP32 + lock/LEDs
    duty_cycle_drive_fraction: float = 0.65
    reaction_time_s: float = 0.15
    braking_decel_mps2: float = 2.0


def compute_agv_metrics(p: AGVDesignParams) -> dict:
    total_mass = p.payload_mass_kg + p.chassis_mass_kg
    incline_rad = math.radians(p.max_incline_deg)

    # Forces (N)
    f_rolling = p.rolling_coeff * total_mass * GRAVITY * math.cos(incline_rad)
    f_grade = total_mass * GRAVITY * math.sin(incline_rad)
    f_accel = total_mass * p.target_accel_mps2
    f_total_peak = f_rolling + f_grade + f_accel
    f_cruise_flat = p.rolling_coeff * total_mass * GRAVITY

    # Wheel & Motor requirements
    torque_total_peak_nm = (f_total_peak * p.wheel_radius_m) / p.drivetrain_efficiency
    torque_per_wheel_peak_nm = torque_total_peak_nm / p.num_drive_wheels
    torque_per_wheel_cruise_nm = (
        (f_cruise_flat * p.wheel_radius_m) / p.drivetrain_efficiency
    ) / p.num_drive_wheels
    torque_per_wheel_grade_nm = (
        ((f_rolling + f_grade) * p.wheel_radius_m) / p.drivetrain_efficiency
    ) / p.num_drive_wheels

    wheel_rpm_max = (p.max_speed_mps / (2.0 * math.pi * p.wheel_radius_m)) * 60.0
    wheel_omega_max = p.max_speed_mps / p.wheel_radius_m

    mech_power_peak_w = f_total_peak * p.max_speed_mps
    elec_power_peak_w = mech_power_peak_w / p.drivetrain_efficiency
    elec_power_cruise_w = (f_cruise_flat * p.max_speed_mps) / p.drivetrain_efficiency

    # Power & Battery endurance
    avg_drive_power_w = (
        elec_power_cruise_w * p.duty_cycle_drive_fraction
        + 0.25 * elec_power_peak_w * (1.0 - p.duty_cycle_drive_fraction)
    )
    total_avg_power_w = avg_drive_power_w + p.auxiliary_power_w
    battery_energy_wh = p.battery_voltage_v * p.battery_capacity_ah
    usable_energy_wh = battery_energy_wh * p.usable_soc_fraction
    estimated_runtime_h = usable_energy_wh / total_avg_power_w
    estimated_range_km = (
        estimated_runtime_h * p.duty_cycle_drive_fraction * p.max_speed_mps * 3.6
    )

    # Currents
    peak_current_a = (elec_power_peak_w + p.auxiliary_power_w) / p.battery_voltage_v
    cruise_current_a = (elec_power_cruise_w + p.auxiliary_power_w) / p.battery_voltage_v

    # Safety & Braking
    stopping_dist_m = (
        p.max_speed_mps * p.reaction_time_s
        + (p.max_speed_mps ** 2) / (2.0 * p.braking_decel_mps2)
    )
    peak_torque_safety_factor = p.motor_peak_torque_nm / torque_per_wheel_peak_nm
    continuous_torque_safety_factor = (
        p.motor_continuous_torque_nm / torque_per_wheel_grade_nm
    )

    return {
        "parameters": asdict(p),
        "mass_and_forces": {
            "gross_vehicle_weight_kg": round(total_mass, 2),
            "rolling_resistance_N": round(f_rolling, 2),
            "grade_force_6deg_N": round(f_grade, 2),
            "acceleration_force_N": round(f_accel, 2),
            "peak_tractive_force_N": round(f_total_peak, 2),
            "flat_cruise_force_N": round(f_cruise_flat, 2),
        },
        "drivetrain": {
            "max_wheel_rpm": round(wheel_rpm_max, 2),
            "max_wheel_rad_s": round(wheel_omega_max, 2),
            "required_peak_torque_per_wheel_Nm": round(torque_per_wheel_peak_nm, 2),
            "required_grade_torque_per_wheel_Nm": round(torque_per_wheel_grade_nm, 2),
            "required_cruise_torque_per_wheel_Nm": round(torque_per_wheel_cruise_nm, 2),
            "peak_torque_safety_factor": round(peak_torque_safety_factor, 2),
            "continuous_grade_safety_factor": round(continuous_torque_safety_factor, 2),
            "peak_electrical_drive_power_W": round(elec_power_peak_w, 2),
            "cruise_electrical_drive_power_W": round(elec_power_cruise_w, 2),
        },
        "power_and_endurance": {
            "battery_energy_Wh": round(battery_energy_wh, 2),
            "usable_energy_Wh": round(usable_energy_wh, 2),
            "average_total_load_W": round(total_avg_power_w, 2),
            "peak_bus_current_A": round(peak_current_a, 2),
            "cruise_bus_current_A": round(cruise_current_a, 2),
            "estimated_runtime_hours": round(estimated_runtime_h, 2),
            "estimated_range_km": round(estimated_range_km, 2),
        },
        "safety": {
            "emergency_stopping_distance_m": round(stopping_dist_m, 3),
            "recommended_lidar_stop_zone_m": round(stopping_dist_m * 1.6, 2),
            "load_cell_capacity_total_kg": 400.0,
            "load_cell_overhead_factor": round(400.0 / p.payload_mass_kg, 2),
        },
    }


def format_report(metrics: dict) -> str:
    lines = [
        "======================================================================",
        " SECURE AUTONOMOUS DELIVERY ROBOT (AGV-200) - ENGINEERING REPORT",
        "======================================================================",
        f" Gross Vehicle Weight (GVW) : {metrics['mass_and_forces']['gross_vehicle_weight_kg']} kg "
        f"(200 kg payload + 65 kg chassis)",
        f" Peak Tractive Force (6 deg): {metrics['mass_and_forces']['peak_tractive_force_N']} N",
        f" Max Wheel Speed            : {metrics['drivetrain']['max_wheel_rpm']} RPM (@ 1.5 m/s)",
        f" Required Peak Torque/Wheel : {metrics['drivetrain']['required_peak_torque_per_wheel_Nm']} Nm "
        f"(Motor Peak: 60 Nm, SF = {metrics['drivetrain']['peak_torque_safety_factor']}x)",
        f" Required Grade Torque/Wheel: {metrics['drivetrain']['required_grade_torque_per_wheel_Nm']} Nm "
        f"(Motor Cont: 25 Nm, SF = {metrics['drivetrain']['continuous_grade_safety_factor']}x)",
        f" Peak Electrical Drive Power: {metrics['drivetrain']['peak_electrical_drive_power_W']} W "
        f"(Dual 800W = 1600W rated)",
        f" Battery Pack               : 48V 60Ah LiFePO4 ({metrics['power_and_endurance']['battery_energy_Wh']} Wh)",
        f" Peak / Cruise Bus Current  : {metrics['power_and_endurance']['peak_bus_current_A']} A / "
        f"{metrics['power_and_endurance']['cruise_bus_current_A']} A",
        f" Estimated Endurance        : {metrics['power_and_endurance']['estimated_runtime_hours']} hours "
        f"(~{metrics['power_and_endurance']['estimated_range_km']} km)",
        f" E-Stop Braking Distance    : {metrics['safety']['emergency_stopping_distance_m']} m "
        f"(LiDAR Stop Zone: {metrics['safety']['recommended_lidar_stop_zone_m']} m)",
        "======================================================================",
    ]
    return "\n".join(lines)


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    out_dir = repo_root / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)

    metrics = compute_agv_metrics(AGVDesignParams())
    (out_dir / "engineering_calculations.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    report = format_report(metrics)
    (out_dir / "engineering_calculations.txt").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
