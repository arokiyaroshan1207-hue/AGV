# Hardware Bill of Materials (BOM) & 200 kg Engineering Sizing

Full machine-readable BOM: [bom.csv](../hardware/bom.csv) | Sizing script: [calculations.py](../hardware/calculations.py)

## 1. Mechanical & Drivetrain Sizing Summary (265 kg GVW)
- **Payload Capacity**: `200.0 kg` (verified by 4× 100 kg shear-beam load cells, 2.0× overhead)
- **Chassis Mass**: `65.0 kg` → **Gross Vehicle Weight (GVW)**: `265.0 kg`
- **Maximum Speed**: `1.50 m/s` (`5.4 km/h`, `143.24 RPM` on 200 mm PU wheels)
- **Maximum Design Grade**: `6.0°` ramp (`10.5%` incline)
- **Peak Tractive Force (6° + 0.5 m/s² accel)**: `468.87 N`
- **Required Peak Torque / Wheel**: `27.58 Nm` (800W 15:1 planetary motor delivers `60 Nm` peak → **2.18× Safety Factor**)
- **Required Grade Torque / Wheel**: `19.79 Nm` (motor continuous `25 Nm` → **1.26× Safety Factor**)
- **Peak Electrical Drive Power**: `827.42 W` (dual 800W = `1600 W` continuous capacity)
- **Battery Pack**: `48V 60Ah LiFePO4` (`2880 Wh`), ~`11.03 hours` estimated mixed-duty runtime (`~38.7 km`)
- **Emergency Braking Distance**: `0.787 m` (LiDAR hard-stop zone set to `1.26 m`, ultrasonic hard cutoff at `0.55 m`)

## 2. Major Hardware Subsystems
1. **Chassis**: 6061-T6 40×40 mm aluminum extrusion frame (`1100 × 750 × 320 mm`) with 5 mm deck plate.
2. **Propulsion**: 2× 48V 800W 15:1 planetary geared BLDC motors with 1024 PPR encoders + 2× ODrive Pro / VESC CAN drivers + 4× 200 kg swivel casters.
3. **Compute**: NVIDIA Jetson Orin Nano 8GB + ESP32-S3-WROOM-1 + `TJA1051T/3` isolated CAN transceiver.
4. **Navigation Sensors**: Slamtec `RPLIDAR S2` (30 m IP65), Intel `RealSense D435i`, Bosch `BNO085` 9-DOF IMU, 4× `JSN-SR04T` ultrasonic bumpers.
5. **Security & Tracking**: `PN532` NFC reader, 24V solenoid lock + reed switch, 4× 100 kg load cells + `HX711`, `SIM7600G-H` 4G LTE + `u-blox NEO-M9N` GNSS.
