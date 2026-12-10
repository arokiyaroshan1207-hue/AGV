# Commissioning, Calibration & Safety Checklist — AGV-200

## 1. Pre-Power Electrical & Mechanical Inspection
1. Verify `F1` (100A ANL ceramic fuse) is installed within 15 cm of the 48V 60Ah LiFePO4 positive terminal.
2. Confirm `K1` (150A E-Stop contactor) opens the 48V traction bus when the rear mushroom E-Stop is pressed, while the 12V Jetson/IoT rail remains energized.
3. Verify `120 Ω` CAN termination resistors at both ends of the `CAN_H / CAN_L` twisted pair (`60 Ω` measured with power off).
4. Check star-point ground continuity (`< 0.1 Ω`) across chassis frame, battery negative, DC-DC converters, and logic ground.

## 2. HX711 200 kg Load-Cell Calibration
1. Empty the cargo bay and record raw ADC zero offset (`loadScale.tare()`).
2. Place certified calibration weights (`50 kg`, `100 kg`, `200 kg`) centered over the weighing frame.
3. Adjust `loadScale.set_scale(2280.0f)` in [main.cpp](../firmware/esp32_safety_iot/src/main.cpp) until error is `< ±0.2 kg` across `0–200 kg`.
4. Verify `ParcelReadAutomation` weight tolerance (`±2.5 kg`) in [parcel_reader.py](../onboard/parcel_reader.py).

## 3. Motor & Safety Interlock Verification
1. Lift drive wheels onto service blocks and command `0.5 m/s` forward via `/api/command`; verify left/right wheel rotation directions match [motor_drive_config.yaml](../firmware/motor_drive_config.yaml).
2. Disconnect USB-UART link between Jetson and ESP32-S3; confirm motors halt within `500 ms` (watchdog timeout).
3. Place a test obstacle `0.45 m` in front of any `JSN-SR04T` sonar; confirm immediate transition to `OBSTACLE_HOLD`.
4. With cargo bay `LOCKED`, open the door reed switch; confirm immediate transition to `TAMPER_ALERT` and dashboard notification.
