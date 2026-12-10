# Secure Autonomous Delivery Robot (AGV-200)

[![3D AGV Hero Render](media/agv_3d_design_hero.jpg)](media/agv_3d_design_hero.jpg)

A complete engineering, hardware, 3D CAD, embedded firmware, autonomous navigation, cryptographic security, and live IoT monitoring platform for a **200 kg payload Secure Autonomous Delivery Robot (AGV-200)**.

---

## Key Capabilities
- **200 kg Payload Platform (265 kg GVW)**: Dual 800W 48V BLDC geared motors (`60 Nm` peak/wheel, `2.18×` torque safety factor on 6° ramps), `48V 60Ah` (2.88 kWh) LiFePO4 battery (~11 hr runtime), and 4× 100 kg load cells (`HX711`).
- **Real-Time Embedded Safety (`firmware/esp32_safety_iot/`)**: ESP32-S3 RTOS controller managing 1 Mbps CAN motor control, 500 ms watchdog, hardware E-Stop contactor loop, 4× ultrasonic bumpers, and door tamper reed switch.
- **Autonomous Navigation (`onboard/`)**: A* global path planning, 360° LiDAR raycast/obstacle avoidance, and 200 kg inertia-aware differential-drive velocity ramping.
- **End-to-End Security (`onboard/security.py`)**: **HMAC-SHA256** signed telemetry/commands with monotonic anti-replay nonces, **AES-256-GCM** payload encryption, and dual **NFC (`PN532`) + single-use 6-digit OTP** solenoid cargo unlock.
- **Live IoT Command Center (`backend/` & `dashboard/`)**: FastAPI + WebSocket server driving a live web dashboard with an **interactive 3D Digital Twin**, **360° LiDAR polar scan**, real-time speed/current/SoC charts, and remote OTP/E-Stop controls.

---

## 3D Model Design, Exploded CAD & Working 3D Simulation Video

| Hero 3D Studio Render | Exploded 3D Subsystems |
| :---: | :---: |
| ![AGV 3D Hero](media/agv_3d_design_hero.jpg) | ![AGV 3D Exploded](media/agv_3d_exploded_cad.jpg) |

| Parametric 4-View CAD Blueprint | 3D Working Simulation Video |
| :---: | :---: |
| ![CAD Orthographic](media/agv_cad_orthographic.png) | ![3D Working Preview](media/agv_3d_working_preview.gif) |

- **Full HD Working Video**: [agv_3d_working_simulation.mp4](media/agv_3d_working_simulation.mp4) (1280×720 @ 24 fps: 360° CAD inspection → autonomous obstacle avoidance → NFC/OTP unlock & 200 kg payload delivery)
- **3D CAD Mesh Files**: [agv_200_assembly.stl](cad/agv_200_assembly.stl) | [agv_200_assembly.obj](cad/agv_200_assembly.obj)

---

## System Architecture, Circuit Schematic & Wiring Diagrams

### 1. Four-Layer System Architecture
![System Architecture](diagrams/system_architecture.png)

### 2. Electrical Circuit Schematic (48V / 24V / 12V / 5V / 3.3V)
![Circuit Schematic](diagrams/circuit_schematic.png)

### 3. Physical Wiring Harness & Connector Pinout
![Wiring Diagram](diagrams/wiring_diagram.png)

### 4. Mission State Machine, Read Automation & Security Flow
![Security & State Flow](diagrams/security_and_state_flow.png)

Detailed documentation & schemas:
- [docs/architecture.md](docs/architecture.md)
- [docs/circuit_and_wiring.md](docs/circuit_and_wiring.md) | [hardware/wiring_harness.csv](hardware/wiring_harness.csv) | [hardware/agv_netlist.csv](hardware/agv_netlist.csv)
- [docs/hardware_bom.md](docs/hardware_bom.md) | [hardware/bom.csv](hardware/bom.csv) | [firmware/motor_drive_config.yaml](firmware/motor_drive_config.yaml)
- [docs/api_and_telemetry_schema.md](docs/api_and_telemetry_schema.md) | [hardware/telemetry_schema.json](hardware/telemetry_schema.json)
- [docs/commissioning_and_safety.md](docs/commissioning_and_safety.md)

---

## Verified Simulation, Read Automation & Engineering Outputs

![Mission Telemetry Plots](outputs/mission_telemetry_plots.png)

- **Engineering Calculations**: [outputs/engineering_calculations.txt](outputs/engineering_calculations.txt) | [outputs/engineering_calculations.json](outputs/engineering_calculations.json)
- **Signed Mission Telemetry Log**: [outputs/mission_telemetry_sample.jsonl](outputs/mission_telemetry_sample.jsonl) | [outputs/mission_summary.json](outputs/mission_summary.json)
- **Parcel Read Automation (QR + NFC + Load Cell)**: [outputs/sample_parcel_qr.png](outputs/sample_parcel_qr.png) | [outputs/parcel_read_audit.json](outputs/parcel_read_audit.json)
- **Automated Test Results**: [outputs/test_results.txt](outputs/test_results.txt) | CI: [.github/workflows/ci.yml](.github/workflows/ci.yml)

---

## Repository Structure
```text
AGV/
├── backend/                  # FastAPI + WebSocket IoT server & HMAC verifier
├── cad/                      # Parametric STL/OBJ 3D CAD generator & exported meshes
├── dashboard/                # Live IoT web dashboard (3D Digital Twin + 2D LiDAR + charts)
├── diagrams/                 # System architecture, circuit schematic & wiring PNGs
├── docs/                     # Architecture, BOM, and wiring documentation
├── firmware/esp32_safety_iot/# PlatformIO C++ firmware for ESP32-S3 safety & CAN bridge
├── hardware/                 # BOM CSV, wiring harness CSV, 200kg sizing math & diagram gen
├── media/                    # 3D hero/exploded renders, CAD blueprint, MP4 video & preview GIF
├── onboard/                  # Python kinematics, A* navigation, AES/HMAC security & AGV agent
├── outputs/                  # Verified telemetry logs, plots, calculations & pytest results
├── simulation/               # 3D working video renderer & mission output generator
└── tests/                    # Pytest verification suite
```

---

## Quick Start

### 1. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 2. Live Website Dashboard (GitHub Pages + Local FastAPI Server)
- **Live Hosted Dashboard**: `https://arokiyaroshan1207-hue.github.io/AGV/` (deployed automatically via [.github/workflows/pages.yml](.github/workflows/pages.yml); runs the interactive 3D Digital Twin, 360° LiDAR scan, charts, and OTP cargo lock directly in the browser)
- **Run with Live FastAPI WebSocket Backend**:
```bash
uvicorn backend.server:app --host 0.0.0.0 --port 8000
```
Open `http://localhost:8000` in your browser and click **Start Live Mission Sim** to stream live HMAC-verified WebSocket telemetry.

### 3. Regenerate Calculations, Diagrams, CAD, Video & Outputs
```bash
python hardware/calculations.py
python hardware/generate_diagrams.py
python cad/generate_cad.py
python simulation/render_3d_video.py
python -m simulation.generate_outputs
python -m onboard.parcel_reader
```

### 4. Run Verification Tests
```bash
pytest -v
```
