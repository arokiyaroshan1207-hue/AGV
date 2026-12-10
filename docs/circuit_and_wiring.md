# Circuit Schematic & Physical Wiring Guide — AGV-200

## 1. Electrical Circuit Schematic
![Circuit Schematic](../diagrams/circuit_schematic.png)

### Power Rail Isolation & Protection Strategy
| Rail | Source | Fuse / Protection | Consumers |
| :--- | :--- | :--- | :--- |
| **+48V Unswitched** | 48V 60Ah LiFePO4 `BAT+` | `F1`: 100A ANL Fuse + BMS OCP | `U1` (12V Buck), `K1` Contactor Input |
| **+48V Switched Traction** | Post `K1` 150A E-Stop Contactor | 50A Inline Midi Fuse per Driver | Left & Right 800W BLDC Drivers |
| **+24V Actuator Rail** | `U3`: 48V → 24V 10A Buck (Post-E-Stop) | 10A Fuse + `1N5408` Flyback Diode | 24V Solenoid Lock, Warning Beacon |
| **+12V Compute Rail** | `U1`: 48V → 12V 10A Buck (Pre-E-Stop) | 15A Fuse + TVS + LC Pi Filter | Jetson Orin Nano 8GB, LTE/GPS Modem |
| **+5V / +3.3V Logic Rail** | `U2`: 12V → 5V 5A Buck | 5A Polyfuse + `SMBJ5.0A` TVS | ESP32-S3, RPLIDAR S2, HX711, Sonar, LEDs |

> **Safety Design Note**: Compute (`12V`) and IoT (`5V`) sit **pre-contactor** so telemetry, GPS tracking, and E-Stop fault reporting stay online even after the hardware E-Stop cuts `48V` traction power to the motors.

## 2. Physical Wiring Harness & Pinout Diagram
![Wiring Diagram](../diagrams/wiring_diagram.png)

### Key ESP32-S3 GPIO Mapping
- `GPIO4 / GPIO5`: TWAI CAN TX / RX → `TJA1051T/3` isolated CAN transceiver (1 Mbps, 120 Ω end resistors)
- `GPIO8 / GPIO9`: I2C SDA / SCL (400 kHz, 4.7 kΩ pull-ups) → `PN532` NFC + `BNO085` IMU
- `GPIO12 / GPIO13`: `HX711` DOUT / PD_SCK (4× 100 kg load cells via Wheatstone combiner)
- `GPIO14`: Cargo bay magnetic reed tamper switch (`INPUT_PULLUP`)
- `GPIO15`: Opto-isolated hardware E-Stop auxiliary feedback
- `GPIO21`: `IRLZ44N` N-MOSFET gate (100 Ω series + 10 kΩ pull-down) driving 24V solenoid lock
- `GPIO38`: `WS2812B` 360° status LED strip (330 Ω series data resistor + 1000 µF cap)
- `GPIO39–48`: 4× `JSN-SR04T` ultrasonic triggers & echoes (echo stepped down 5V → 3.3V via 1 kΩ / 2 kΩ divider)

Full point-to-point harness table: [wiring_harness.csv](../hardware/wiring_harness.csv).
