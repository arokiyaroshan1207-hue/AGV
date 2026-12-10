# System & Security Architecture — AGV-200

## 1. Overview
The **AGV-200** is a **200 kg payload Secure Autonomous Delivery Robot** engineered for indoor industrial corridors, hospitals, and campus logistics (265 kg Gross Vehicle Weight). It combines deterministic real-time embedded safety with SLAM-based autonomous navigation, cryptographic parcel access control, and a live WebSocket IoT digital-twin dashboard.

![System Architecture](../diagrams/system_architecture.png)

## 2. Four-Layer Architecture

### Layer 1 — Physical Actuation, Power & Payload Security
- **Drivetrain**: Dual 800 W 48V BLDC planetary geared hub motors (`25 Nm` continuous, `60 Nm` peak per wheel) with 200 mm polyurethane drive tires and four 200 kg-rated corner swivel casters.
- **Power**: 48V 60Ah (2.88 kWh) LiFePO4 battery pack with a 100A Smart CAN BMS, 100A ANL ceramic fuse, and a 150A dual-channel NC Emergency Stop contactor.
- **Cargo Security Bay**: Lockable 800 × 620 × 350 mm aluminum/steel enclosure mounted over 4× 100 kg shear-beam load cells (400 kg combined capacity), secured by a 24V solenoid deadbolt and magnetic reed tamper switch.

### Layer 2 — Real-Time Embedded Control & Safety Bridge (`firmware/esp32_safety_iot/`)
- **Controller**: ESP32-S3-WROOM-1 running a deterministic 50 Hz control & safety loop.
- **CAN Bus**: 1 Mbps isolated TWAI CAN bus (`TJA1051T/3`) driving dual ODrive/VESC motor controllers and reading BMS telemetry.
- **Safety Interlocks**:
  - Hardware E-Stop auxiliary feedback (`GPIO15`)
  - 500 ms communication watchdog (auto-stops motors if Jetson link drops)
  - 4× IP67 ultrasonic bumper sensors (`JSN-SR04T`, `< 0.55 m` hard hold)
  - Door reed tamper monitor (`TAMPER_ALERT` if opened while `locked == true`)

### Layer 3 — Onboard Autonomous Compute (`onboard/`)
- **Compute**: NVIDIA Jetson Orin Nano 8GB (or Raspberry Pi 5 8GB).
- **Navigation**: `WarehouseNavigator` executes A* global path planning (`onboard/navigation.py`) combined with 360° LiDAR (`RPLIDAR S2`) + RGB-D (`RealSense D435i`) reactive obstacle avoidance.
- **Inertia-Aware Kinematics**: `DifferentialKinematics` (`onboard/kinematics.py`) scales acceleration limits dynamically based on live 0–200 kg load-cell weight to prevent wheel slip or cargo shift.

### Layer 4 — Encrypted IoT Telemetry & Live Dashboard (`backend/` & `dashboard/`)
- **Transport**: FastAPI + WebSockets (`TLS 1.3` / `WSS` in deployment, `SIM7600G-H` 4G LTE + `NEO-M9N` GNSS outdoor fallback).
- **Dashboard**: Interactive 3D Digital Twin, live 360° LiDAR polar scan, real-time velocity/current/SoC plots, and remote OTP/NFC/E-Stop command center.

## 3. Security Model
1. **Command & Telemetry Integrity**: Every packet between the onboard compute, ESP32-S3, and IoT server is wrapped in an envelope `{nonce, payload, hmac}` signed with **HMAC-SHA256** and checked with monotonic nonces to defeat replay attacks.
2. **Confidentiality**: Sensitive cargo metadata is encrypted with **AES-256-GCM** (`onboard/security.py`).
3. **Dual-Factor Physical Delivery Access**: The cargo bay solenoid unlocks only upon valid **NFC badge UID** (`PN532`) or single-use **6-digit OTP** issued via the IoT server.
