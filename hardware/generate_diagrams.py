"""Generate high-resolution engineering diagrams for the 200 kg Secure AGV.

Uses orthogonal Manhattan bus routing in dedicated corridors so wires never
cross over component text labels.

Produces:
1. diagrams/system_architecture.png
2. diagrams/circuit_schematic.png
3. diagrams/wiring_diagram.png
"""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

plt.rcParams["font.family"] = "DejaVu Sans"


def _box(ax, x, y, w, h, title, body="", fc="#1e293b", ec="#38bdf8", tc="#f8fafc",
         bc="#cbd5e1", lw=1.8, title_size=9.8, body_size=8.0, radius=0.010):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.004,rounding_size={radius}",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=4
    )
    ax.add_patch(patch)
    if body:
        ax.text(x + w / 2, y + h - 0.018, title, ha="center", va="top",
                color=tc, fontsize=title_size, fontweight="bold", zorder=5)
        ax.text(x + w / 2, y + (h - 0.026) / 2, body, ha="center", va="center",
                color=bc, fontsize=body_size, linespacing=1.32, zorder=5)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                color=tc, fontsize=title_size, fontweight="bold", zorder=5)


def _arrow(ax, x1, y1, x2, y2, color="#38bdf8", label="", style="-|>", lw=1.8,
           ls="-", lx=None, ly=None, fontsize=7.6):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle=style, mutation_scale=12,
        color=color, linewidth=lw, linestyle=ls, zorder=6
    )
    ax.add_patch(arr)
    if label:
        mx = lx if lx is not None else (x1 + x2) / 2
        my = ly if ly is not None else (y1 + y2) / 2
        ax.text(mx, my, label, ha="center", va="center", color=color,
                fontsize=fontsize, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.16", facecolor="#0b1120", edgecolor="none", alpha=0.92),
                zorder=7)


def _orth(ax, pts, color="#38bdf8", label="", label_pos=None, lw=1.9, ls="-",
          end_arrow=True, start_arrow=False, fontsize=7.6):
    """Draw orthogonal polyline with optional arrowheads at start/end and clean label."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    if len(pts) > 2:
        ax.plot(xs[:-1], ys[:-1], color=color, lw=lw, ls=ls, solid_capstyle="round", zorder=3)
        p_prev, p_last = pts[-2], pts[-1]
    else:
        p_prev, p_last = pts[0], pts[1]

    if end_arrow:
        arr = FancyArrowPatch(p_prev, p_last, arrowstyle="-|>", mutation_scale=12,
                              color=color, lw=lw, ls=ls, zorder=3)
        ax.add_patch(arr)
    elif len(pts) == 2:
        ax.plot(xs, ys, color=color, lw=lw, ls=ls, zorder=3)

    if start_arrow and len(pts) >= 2:
        arr_s = FancyArrowPatch(pts[1], pts[0], arrowstyle="-|>", mutation_scale=12,
                                color=color, lw=lw, ls=ls, zorder=3)
        ax.add_patch(arr_s)

    if label and label_pos:
        ax.text(label_pos[0], label_pos[1], label, ha="center", va="center", color=color,
                fontsize=fontsize, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.15", facecolor="#0b1120", edgecolor="none", alpha=0.92),
                zorder=7)


def _junction(ax, x, y, color):
    ax.add_patch(Circle((x, y), radius=0.0045, facecolor=color, edgecolor="none", zorder=6))


def build_system_architecture(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(16, 10.5), dpi=180)
    fig.patch.set_facecolor("#0b1120")
    ax.set_facecolor("#0b1120")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.968, "SECURE AUTONOMOUS DELIVERY ROBOT (AGV-200) — SYSTEM ARCHITECTURE",
            ha="center", va="center", color="#f8fafc", fontsize=15.5, fontweight="bold")
    ax.text(0.5, 0.938, "200 kg Payload Platform | Real-Time Embedded Safety | Encrypted IoT Telemetry & Live Digital Twin Dashboard",
            ha="center", va="center", color="#94a3b8", fontsize=10.2)

    layers = [
        (0.03, 0.72, 0.94, 0.185, "LAYER 4: CLOUD / EDGE IoT COMMAND CENTER & LIVE MONITORING", "#0f172a", "#38bdf8"),
        (0.03, 0.49, 0.94, 0.19,  "LAYER 3: ONBOARD AUTONOMOUS COMPUTE & SECURITY ENGINE (Jetson Orin Nano)", "#0f172a", "#a855f7"),
        (0.03, 0.25, 0.94, 0.20,  "LAYER 2: REAL-TIME EMBEDDED CONTROL & SAFETY BRIDGE (ESP32-S3 + Dual CAN)", "#0f172a", "#22c55e"),
        (0.03, 0.02, 0.94, 0.19,  "LAYER 1: PHYSICAL ACTUATION, SENSING, PAYLOAD SECURITY & 48V POWER", "#0f172a", "#f59e0b"),
    ]
    for x, y, w, h, lbl, fc, ec in layers:
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.012",
                           facecolor=fc, edgecolor=ec, linewidth=1.6, linestyle="--", alpha=0.92, zorder=1)
        ax.add_patch(p)
        ax.text(x + 0.015, y + h - 0.014, lbl, ha="left", va="top", color=ec, fontsize=9.3, fontweight="bold", zorder=2)

    # Layer 4
    _box(ax, 0.06, 0.74, 0.26, 0.12, "FastAPI + WebSocket IoT Core",
         "TLS 1.3 | HMAC-SHA256 Auth\nCommand Dispatch & Fleet State\nSQLite / JSONL Audit Log", fc="#172554", ec="#60a5fa")
    _box(ax, 0.37, 0.74, 0.28, 0.12, "Live Web IoT Dashboard",
         "Interactive 3D Digital Twin\n2D LiDAR & Waypoint Map\nBattery, Speed & 200kg Load Charts", fc="#172554", ec="#38bdf8")
    _box(ax, 0.70, 0.74, 0.24, 0.12, "Security & Delivery Portal",
         "OTP / NFC Authorization\nTamper & E-Stop Alerts\nOperator Remote Override", fc="#172554", ec="#f472b6")
    _arrow(ax, 0.32, 0.80, 0.37, 0.80, "#38bdf8", "WSS", style="<->")
    _arrow(ax, 0.65, 0.80, 0.70, 0.80, "#f472b6", "REST", style="<->")

    # Layer 3
    _box(ax, 0.06, 0.51, 0.21, 0.125, "Perception & SLAM",
         "RPLIDAR S2 (360° Scan)\nRealSense D435i Depth\nEKF Sensor Fusion", fc="#2e1065", ec="#c084fc")
    _box(ax, 0.30, 0.51, 0.22, 0.125, "Path & Motion Planner",
         "A* Global + DWA Local\n200kg Inertia Ramper\nDynamic Obstacle Avoidance", fc="#2e1065", ec="#a855f7")
    _box(ax, 0.55, 0.51, 0.20, 0.125, "Crypto & Auth Agent",
         "AES-256-GCM Telemetry\nHMAC-SHA256 Signing\nNonce Anti-Replay Guard", fc="#2e1065", ec="#e879f9")
    _box(ax, 0.78, 0.51, 0.16, 0.125, "4G LTE + GNSS Link",
         "SIM7600G-H LTE\nu-blox NEO-M9N GPS\nWi-Fi 6 Primary", fc="#2e1065", ec="#38bdf8")
    _arrow(ax, 0.27, 0.572, 0.30, 0.572, "#c084fc")
    _arrow(ax, 0.52, 0.572, 0.55, 0.572, "#e879f9")
    _arrow(ax, 0.75, 0.572, 0.78, 0.572, "#38bdf8")

    # Inter-layer L3 <-> L4 orthogonal
    _orth(ax, [(0.65, 0.635), (0.65, 0.695), (0.19, 0.695), (0.19, 0.74)],
          color="#38bdf8", label="Signed WSS / MQTT (TLS 1.3)", label_pos=(0.42, 0.698), start_arrow=True)
    _orth(ax, [(0.86, 0.635), (0.86, 0.74)],
          color="#f472b6", label="OTP / Alert Sync", label_pos=(0.86, 0.698), start_arrow=True)

    # Layer 2
    _box(ax, 0.06, 0.27, 0.23, 0.135, "ESP32-S3 Safety Controller",
         "240 MHz Dual-Core RTOS\n500 ms Watchdog Timer\nHardware E-Stop Interlock", fc="#052e16", ec="#4ade80")
    _box(ax, 0.32, 0.27, 0.22, 0.135, "Differential Drive CAN",
         "TJA1051 Isolated CAN (1 Mbps)\nDual ODrive/VESC FOC Loops\n1024 PPR Encoder Feedback", fc="#052e16", ec="#22c55e")
    _box(ax, 0.57, 0.27, 0.18, 0.135, "Payload & Access I/O",
         "HX711 24-bit Load Amp\nPN532 NFC Reader (I2C)\n24V Solenoid MOSFET", fc="#052e16", ec="#34d399")
    _box(ax, 0.78, 0.27, 0.16, 0.135, "Bumper & IMU Fusion",
         "BNO085 9-DOF AHRS\n4x JSN-SR04T Sonar\nWS2812B Status Ring", fc="#052e16", ec="#86efac")
    _arrow(ax, 0.29, 0.338, 0.32, 0.338, "#4ade80", style="<->")

    # Inter-layer L2 <-> L3
    _orth(ax, [(0.41, 0.51), (0.41, 0.468), (0.175, 0.468), (0.175, 0.405)],
          color="#4ade80", label="USB/UART 921600 bps (Framed + CRC)", label_pos=(0.30, 0.468), start_arrow=True)
    _orth(ax, [(0.66, 0.51), (0.66, 0.405)],
          color="#34d399", label="NFC / Lock Cmd", label_pos=(0.66, 0.468), start_arrow=True)

    # Layer 1
    _box(ax, 0.05, 0.04, 0.20, 0.125, "48V 60Ah LiFePO4 Power",
         "2.88 kWh | 100A Smart BMS\nE-Stop Contactor + 100A Fuse\n48V/24V/12V/5V Bucks", fc="#451a03", ec="#fbbf24")
    _box(ax, 0.28, 0.04, 0.23, 0.125, "Dual 800W BLDC Drivetrain",
         "2x 800W 15:1 Planetary Hub\n200mm PU Wheels + 4 Casters\n265 kg GVW @ 1.5 m/s", fc="#451a03", ec="#f59e0b")
    _box(ax, 0.54, 0.04, 0.21, 0.125, "200kg Secure Cargo Bay",
         "4x 100kg Shear Load Cells\n24V Electromagnetic Lock\nReed Tamper Switch", fc="#451a03", ec="#fb923c")
    _box(ax, 0.78, 0.04, 0.17, 0.125, "Nav & Safety Sensors",
         "RPLIDAR S2 + D435i\nDual-Channel E-Stop\n4x IP67 Ultrasonic", fc="#451a03", ec="#facc15")

    _arrow(ax, 0.15, 0.27, 0.15, 0.165, "#fbbf24", "BMS CAN", style="<->", ly=0.225)
    _arrow(ax, 0.415, 0.27, 0.415, 0.165, "#f59e0b", "48V 3-Ph + Enc", style="<->", ly=0.225)
    _arrow(ax, 0.65, 0.27, 0.65, 0.165, "#fb923c", "Load / Lock", style="<->", ly=0.225)
    _arrow(ax, 0.865, 0.27, 0.865, 0.165, "#facc15", "Trig / Echo / E-Stop", style="<->", ly=0.225)

    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    fig.savefig(out_path.with_suffix(".svg"), facecolor=fig.get_facecolor())
    plt.close(fig)


def build_circuit_schematic(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(19, 11.5), dpi=180)
    fig.patch.set_facecolor("#0b1120")
    ax.set_facecolor("#0b1120")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.97, "AGV-200 ELECTRICAL CIRCUIT SCHEMATIC & POWER/SIGNAL ISOLATION",
            ha="center", va="center", color="#f8fafc", fontsize=15.5, fontweight="bold")
    ax.text(0.5, 0.942, "48V Main Traction Bus | Isolated DC-DC Rails (24V / 12V / 5V / 3.3V) | Hardware E-Stop Contactor | Flyback & ESD Protection",
            ha="center", va="center", color="#94a3b8", fontsize=10)

    ax.plot([0.04, 0.33], [0.885, 0.885], color="#ef4444", lw=3.2, zorder=2)
    ax.text(0.185, 0.902, "+48V UNSWITCHED (BAT+)", color="#ef4444", fontsize=8.5, fontweight="bold", ha="center")

    ax.plot([0.41, 0.95], [0.885, 0.885], color="#f59e0b", lw=3.2, zorder=2)
    ax.text(0.68, 0.902, "+48V SWITCHED TRACTION BUS (POST E-STOP CONTACTOR)", color="#f59e0b", fontsize=8.5, fontweight="bold", ha="center")

    ax.plot([0.04, 0.95], [0.055, 0.055], color="#64748b", lw=3.2, zorder=2)
    ax.text(0.50, 0.032, "STAR COMMON GROUND (PGND / DGND BONDED AT SINGLE BUSBAR POINT)", color="#94a3b8", fontsize=8.5, fontweight="bold", ha="center")

    _box(ax, 0.04, 0.72, 0.14, 0.12, "48V 60Ah LiFePO4", "16S Pack + 100A BMS\nCAN_H / CAN_L Out\nUVLO / OCP", fc="#450a0a", ec="#ef4444")
    _box(ax, 0.21, 0.74, 0.11, 0.08, "F1: 100A ANL", "Main Ceramic Fuse\n6 AWG XT90-S", fc="#451a03", ec="#fbbf24")
    _box(ax, 0.35, 0.73, 0.13, 0.10, "K1: E-Stop Relay", "150A 48V Contactor\nNC E-Stop Mushroom\n+ AUX_NC Sense", fc="#7f1d1d", ec="#f87171")

    _orth(ax, [(0.11, 0.84), (0.11, 0.885)], "#ef4444")
    _orth(ax, [(0.265, 0.82), (0.265, 0.885)], "#fbbf24")
    _arrow(ax, 0.32, 0.78, 0.35, 0.78, "#ef4444")
    _orth(ax, [(0.415, 0.83), (0.415, 0.885)], "#f59e0b")

    _box(ax, 0.53, 0.71, 0.18, 0.12, "Left BLDC Driver", "ODrive/VESC 50A Fuse\nFOC + 120R CAN Term\nTemp + Shunt Sense", fc="#1e293b", ec="#f59e0b")
    _box(ax, 0.76, 0.71, 0.18, 0.12, "Right BLDC Driver", "ODrive/VESC 50A Fuse\nFOC + CAN Daisy Chain\nRegen Clamp", fc="#1e293b", ec="#f59e0b")
    _orth(ax, [(0.62, 0.885), (0.62, 0.83)], "#f59e0b", "50A", (0.62, 0.858))
    _orth(ax, [(0.85, 0.885), (0.85, 0.83)], "#f59e0b", "50A", (0.85, 0.858))

    _box(ax, 0.53, 0.53, 0.18, 0.11, "M1: Left 800W BLDC", "3-Phase U/V/W (10AWG)\n1024 PPR Encoder (A/B/Z)", fc="#172554", ec="#38bdf8")
    _box(ax, 0.76, 0.53, 0.18, 0.11, "M2: Right 800W BLDC", "3-Phase U/V/W (10AWG)\n1024 PPR Encoder (A/B/Z)", fc="#172554", ec="#38bdf8")
    _arrow(ax, 0.62, 0.71, 0.62, 0.64, "#38bdf8", "3-Ph + Enc", style="<->", ly=0.675)
    _arrow(ax, 0.85, 0.71, 0.85, 0.64, "#38bdf8", "3-Ph + Enc", style="<->", ly=0.675)

    _box(ax, 0.04, 0.53, 0.18, 0.11, "U1: 48V -> 12V (10A)", "15A Fuse (Pre-E-Stop)\nTVS + LC Pi Filter", fc="#1e1b4b", ec="#818cf8")
    _box(ax, 0.28, 0.52, 0.20, 0.13, "Jetson Orin Nano 8GB", "12V Input (5A max)\nUSB3: D435i + RPLIDAR\nUART2: SIM7600 LTE+GPS", fc="#2e1065", ec="#c084fc")
    _orth(ax, [(0.11, 0.72), (0.11, 0.64)], "#ef4444", "48V", (0.11, 0.68))
    _arrow(ax, 0.22, 0.585, 0.28, 0.585, "#818cf8", "12V", ly=0.602)

    _box(ax, 0.04, 0.34, 0.18, 0.11, "U2: 12V -> 5V (5A)", "5A Polyfuse + SMBJ5.0A\nLogic & Sensor Rail", fc="#1e1b4b", ec="#60a5fa")
    _box(ax, 0.28, 0.29, 0.20, 0.16, "ESP32-S3-WROOM-1", "5V->3.3V LDO Onboard\nGPIO4/5: TWAI CAN\nGPIO8/9: I2C | 12/13: HX711\nGPIO15: Opto E-Stop Sense", fc="#052e16", ec="#4ade80")
    _box(ax, 0.53, 0.34, 0.18, 0.11, "U4: TJA1051T/3 CAN", "2.5kV Isolated Transceiver\n120 Ohm Bus Termination\nCANH / CANL Differential", fc="#064e3b", ec="#34d399")
    _box(ax, 0.76, 0.34, 0.18, 0.11, "HX711 + 4x Load Cells", "4x 100kg Wheatstone\nParallel Combiner PCB\n24-bit ADC -> GPIO12/13", fc="#1e293b", ec="#38bdf8")

    _arrow(ax, 0.13, 0.53, 0.13, 0.45, "#818cf8", "12V", ly=0.49)
    _arrow(ax, 0.22, 0.395, 0.28, 0.395, "#60a5fa", "5V", ly=0.412)
    _arrow(ax, 0.38, 0.52, 0.38, 0.45, "#c084fc", "USB/UART", style="<->", ly=0.485)
    _arrow(ax, 0.48, 0.395, 0.53, 0.395, "#4ade80", "TXD/RXD", style="<->", ly=0.414)

    _orth(ax, [(0.71, 0.395), (0.735, 0.395), (0.735, 0.77), (0.71, 0.77)],
          color="#34d399", label="CAN 1Mbps", label_pos=(0.735, 0.67), start_arrow=True)
    _orth(ax, [(0.735, 0.77), (0.76, 0.77)], color="#34d399")
    _junction(ax, 0.735, 0.77, "#34d399")

    _orth(ax, [(0.48, 0.32), (0.505, 0.32), (0.505, 0.305), (0.85, 0.305), (0.85, 0.34)],
          color="#38bdf8", label="HX711 DOUT/SCK", label_pos=(0.62, 0.305), start_arrow=True)

    _box(ax, 0.04, 0.13, 0.18, 0.11, "U3: 48V -> 24V (10A)", "10A Fuse (Post-E-Stop)\nSolenoid & Beacon Rail", fc="#1e1b4b", ec="#fb923c")
    _box(ax, 0.53, 0.12, 0.18, 0.14, "Solenoid Lock Driver", "Q1: IRLZ44N Logic MOSFET\nR1: 100R Gate + 10k PD\nD1: 1N5408 Flyback Diode\n24V 1.5A Lock + Reed SW", fc="#431407", ec="#fb923c")
    _box(ax, 0.76, 0.12, 0.18, 0.14, "NFC, IMU & 4x Sonar", "PN532 NFC + BNO085 (I2C)\n4x JSN-SR04T (5V->3.3V\n1k/2k Voltage Dividers)", fc="#1e293b", ec="#a3e635")

    _orth(ax, [(0.04, 0.78), (0.022, 0.78), (0.022, 0.185), (0.04, 0.185)],
          color="#ef4444", label="48V", label_pos=(0.022, 0.48))

    _orth(ax, [(0.22, 0.185), (0.53, 0.185)], color="#fb923c", label="24V Lock Rail", label_pos=(0.37, 0.185))

    _orth(ax, [(0.38, 0.29), (0.38, 0.24), (0.53, 0.24)],
          color="#4ade80", label="PWM / Reed", label_pos=(0.45, 0.24), start_arrow=True)
    _orth(ax, [(0.45, 0.29), (0.45, 0.275), (0.85, 0.275), (0.85, 0.26)],
          color="#a3e635", label="I2C / Sonar GPIO", label_pos=(0.66, 0.275), start_arrow=True)

    for gx in [0.13, 0.33, 0.62, 0.85]:
        gy_top = 0.13 if gx < 0.2 else (0.29 if gx < 0.5 else 0.12)
        ax.plot([gx, gx], [gy_top, 0.055], color="#64748b", lw=1.4, ls=":", zorder=2)
        _junction(ax, gx, 0.055, "#64748b")

    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    fig.savefig(out_path.with_suffix(".svg"), facecolor=fig.get_facecolor())
    plt.close(fig)


def build_wiring_diagram(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(19, 11), dpi=180)
    fig.patch.set_facecolor("#0b1120")
    ax.set_facecolor("#0b1120")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.97, "AGV-200 PHYSICAL WIRING HARNESS & CONNECTOR PINOUT DIAGRAM",
            ha="center", va="center", color="#f8fafc", fontsize=15.5, fontweight="bold")
    ax.text(0.5, 0.942, "Wire Gauges (6 AWG - 24 AWG) | Industrial Connectors (XT90-S, Anderson 50A, GX16, JST-GH) | Color-Coded Bus Routing",
            ha="center", va="center", color="#94a3b8", fontsize=10)

    legend_items = [
        ("#ef4444", "48V High-Current Power (6-10 AWG)"),
        ("#fb923c", "24V Actuator / Beacon (14-22 AWG)"),
        ("#818cf8", "12V Compute Rail (14-16 AWG)"),
        ("#38bdf8", "5V / 3.3V Logic & USB3 (18-24 AWG)"),
        ("#22c55e", "CAN-FD 1Mbps Twisted Pair (22 AWG)"),
        ("#e879f9", "I2C / SPI / Sensor Signals (24 AWG)"),
    ]
    for idx, (col, txt) in enumerate(legend_items):
        lx = 0.04 + (idx % 3) * 0.32
        ly = 0.902 if idx < 3 else 0.872
        ax.plot([lx, lx + 0.03], [ly, ly], color=col, lw=3.5)
        ax.text(lx + 0.038, ly, txt, color="#e2e8f0", fontsize=8.8, va="center", fontweight="bold")

    _box(ax, 0.04, 0.62, 0.17, 0.21, "48V 60Ah Battery",
         "XT90-S -> 6 AWG Red/Blk\nF1: 100A ANL Fuse\nK1: E-Stop Contactor\nBMS CAN -> TJA1051", fc="#3b0764", ec="#ef4444")
    _box(ax, 0.04, 0.34, 0.17, 0.21, "DC-DC Power Block",
         "48V->12V 10A (14 AWG)\n48V->24V 10A (14 AWG)\n12V->5V 5A (18 AWG)\nStar GND Busbar (6 AWG)", fc="#1e1b4b", ec="#818cf8")
    _box(ax, 0.04, 0.05, 0.17, 0.21, "Front Safety Bumper",
         "E-Stop NC Mushroom\n4x JSN-SR04T (GX12)\nWS2812B Status Strip\n(JST-SM 3-Pin, 22 AWG)", fc="#3f1d0b", ec="#fbbf24")

    _box(ax, 0.29, 0.56, 0.20, 0.25, "Jetson Orin Nano 8GB",
         "PWR: 12V Locking Barrel\nUSB3-1: RealSense D435i\nUSB3-2: RPLIDAR S2\nUSB-C: ESP32-S3 Link\nUART2: SIM7600 LTE+GPS", fc="#172554", ec="#38bdf8")
    _box(ax, 0.29, 0.12, 0.20, 0.34, "ESP32-S3 Control Hub",
         "PWR: 5V JST-XH (18 AWG)\nGPIO4/5: CAN -> TJA1051\nGPIO8/9: I2C -> NFC & IMU\nGPIO12/13: HX711 Load\nGPIO14/21: Reed & Lock\nGPIO15: Opto E-Stop\nGPIO38: WS2812B Ring\nGPIO39-48: 4x Sonar", fc="#052e16", ec="#22c55e")

    _box(ax, 0.57, 0.62, 0.18, 0.19, "Left Drive Assembly",
         "Driver: Anderson 50A (10AWG)\nMotor: 3x MT60 (10 AWG)\nEncoder: GX16 6-Pin Shld\nCAN: JST-GH (120R Term)", fc="#1e293b", ec="#f59e0b")
    _box(ax, 0.57, 0.35, 0.18, 0.20, "Right Drive Assembly",
         "Driver: Anderson 50A (10AWG)\nMotor: 3x MT60 (10 AWG)\nEncoder: GX16 6-Pin Shld\nCAN: JST-GH Daisy Chain", fc="#1e293b", ec="#f59e0b")
    _box(ax, 0.57, 0.05, 0.18, 0.22, "Cargo Security Bay",
         "Solenoid: 24V JST-XH 22AWG\nReed Switch: JST-XH 2-Pin\nPN532 NFC: Qwiic 4-Pin\n4x100kg Load: GX16 4-Pin\nHX711 Combiner Box", fc="#431407", ec="#fb923c")

    _box(ax, 0.80, 0.58, 0.16, 0.23, "Sensor Mast (Top)",
         "RPLIDAR S2 (GH1.25 5V)\nRealSense D435i (USB3.2)\nBNO085 IMU (JST-SH I2C)\nLTE/GPS Puck (SMA RF)", fc="#0f172a", ec="#38bdf8")
    _box(ax, 0.80, 0.25, 0.16, 0.26, "Harness Routing Rules",
         "1. Motor 3-Ph & 48V on\n   Right Frame Channel\n2. CAN/I2C/USB Shielded\n   on Left Frame Channel\n3. Min 50mm separation\n4. Ferrite chokes on USB\n5. Strain relief at joints", fc="#1e293b", ec="#94a3b8")

    _orth(ax, [(0.21, 0.78), (0.245, 0.78), (0.245, 0.845), (0.535, 0.845), (0.535, 0.75), (0.57, 0.75)],
          color="#ef4444", label="48V Busbar (6/10 AWG)", label_pos=(0.39, 0.845))
    _orth(ax, [(0.535, 0.75), (0.535, 0.49), (0.57, 0.49)],
          color="#ef4444", label="48V R-Drv", label_pos=(0.535, 0.60))
    _junction(ax, 0.535, 0.75, "#ef4444")

    _arrow(ax, 0.125, 0.62, 0.125, 0.55, "#ef4444", "48V Aux", ly=0.585)

    _orth(ax, [(0.21, 0.49), (0.25, 0.49), (0.25, 0.65), (0.29, 0.65)],
          color="#818cf8", label="12V 14AWG", label_pos=(0.25, 0.57))
    _orth(ax, [(0.21, 0.41), (0.25, 0.41), (0.25, 0.36), (0.29, 0.36)],
          color="#38bdf8", label="5V 18AWG", label_pos=(0.25, 0.425))
    _orth(ax, [(0.21, 0.36), (0.235, 0.36), (0.235, 0.085), (0.57, 0.085)],
          color="#fb923c", label="24V Lock Rail (14/22 AWG)", label_pos=(0.40, 0.085))

    _orth(ax, [(0.21, 0.18), (0.29, 0.18)], color="#fbbf24", label="E-Stop / Sonar", label_pos=(0.25, 0.205), start_arrow=True)

    _arrow(ax, 0.39, 0.56, 0.39, 0.46, "#38bdf8", "USB-C 921600", style="<->", ly=0.51)

    _orth(ax, [(0.49, 0.79), (0.515, 0.79), (0.515, 0.828), (0.88, 0.828), (0.88, 0.81)],
          color="#38bdf8", label="USB3.2 (D435i + LiDAR) + SMA", label_pos=(0.68, 0.828), start_arrow=True)

    _orth(ax, [(0.49, 0.39), (0.515, 0.39), (0.515, 0.66), (0.57, 0.66)],
          color="#22c55e", label="CAN-H/L (22AWG TP)", label_pos=(0.515, 0.54), start_arrow=True)
    _orth(ax, [(0.515, 0.42), (0.57, 0.42)], color="#22c55e", label="CAN Daisy", label_pos=(0.542, 0.40), start_arrow=True)
    _junction(ax, 0.515, 0.42, "#22c55e")

    _orth(ax, [(0.49, 0.19), (0.57, 0.19)],
          color="#e879f9", label="I2C / HX711 / PWM", label_pos=(0.53, 0.215), start_arrow=True)

    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    fig.savefig(out_path.with_suffix(".svg"), facecolor=fig.get_facecolor())
    plt.close(fig)


def build_security_state_diagram(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(18, 10), dpi=180)
    fig.patch.set_facecolor("#0b1120")
    ax.set_facecolor("#0b1120")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.968, "AGV-200 MISSION STATE MACHINE, READ AUTOMATION & SECURITY FLOW",
            ha="center", va="center", color="#f8fafc", fontsize=15, fontweight="bold")
    ax.text(0.5, 0.938, "Deterministic Safety Interlocks | QR + NFC + HX711 Parcel Verification | HMAC-SHA256 & AES-256-GCM IoT Pipeline",
            ha="center", va="center", color="#94a3b8", fontsize=10)

    # Top: Mission & Safety State Machine
    p_top = FancyBboxPatch((0.03, 0.45), 0.94, 0.45, boxstyle="round,pad=0.004,rounding_size=0.012",
                           facecolor="#0f172a", edgecolor="#38bdf8", lw=1.5, ls="--", zorder=1)
    ax.add_patch(p_top)
    ax.text(0.045, 0.885, "PART A: DETERMINISTIC SAFETY & DELIVERY STATE MACHINE (ESP32-S3 + ONBOARD AGENT)",
            color="#38bdf8", fontsize=9.5, fontweight="bold", va="top")

    _box(ax, 0.05, 0.67, 0.16, 0.14, "1. IDLE / LOADING",
         "QR Manifest Scan\nHX711 Weight Verify\nSolenoid LOCKED", fc="#172554", ec="#38bdf8")
    _box(ax, 0.27, 0.67, 0.17, 0.14, "2. NAVIGATING",
         "A* + LiDAR Avoidance\n200kg Inertia Ramp\n10Hz Signed Telemetry", fc="#052e16", ec="#22c55e")
    _box(ax, 0.50, 0.67, 0.17, 0.14, "3. ARRIVED_LOCKED",
         "At Destination Dock\nMotors Zero-Held\nAwaiting NFC or OTP", fc="#1e1b4b", ec="#818cf8")
    _box(ax, 0.74, 0.67, 0.19, 0.14, "4. UNLOCKED_DELIVERY",
         "NFC/OTP Verified\n24V Solenoid OPEN\nWeight 200 -> 0 kg", fc="#064e3b", ec="#34d399")

    _arrow(ax, 0.21, 0.74, 0.27, 0.74, "#38bdf8", "Dispatch", ly=0.765)
    _arrow(ax, 0.44, 0.74, 0.50, 0.74, "#22c55e", "Goal <0.35m", ly=0.765)
    _arrow(ax, 0.67, 0.74, 0.74, 0.74, "#34d399", "Auth OK", ly=0.765)

    # Fault & Hold States
    _box(ax, 0.27, 0.48, 0.17, 0.12, "OBSTACLE_HOLD",
         "Sonar <0.55m / LiDAR\nImmediate CAN Brake\nAuto-Resume on Clear", fc="#451a03", ec="#f59e0b")
    _box(ax, 0.50, 0.48, 0.17, 0.12, "ESTOP_FAULT",
         "NC E-Stop Pressed\n48V Contactor OPEN\nManual Reset Required", fc="#450a0a", ec="#ef4444")
    _box(ax, 0.74, 0.48, 0.19, 0.12, "TAMPER_ALERT",
         "Reed Open While Locked\nMotors Halted + Siren\nHigh-Priority IoT Alert", fc="#4a044e", ec="#e879f9")

    _arrow(ax, 0.355, 0.67, 0.355, 0.60, "#f59e0b", "Obj <0.55m", style="<->")
    _arrow(ax, 0.44, 0.69, 0.52, 0.60, "#ef4444", "E-Stop / Timeout", ly=0.635)
    _arrow(ax, 0.585, 0.67, 0.75, 0.60, "#e879f9", "Forced Hatch", ly=0.635)

    # Bottom: Read Automation & Cryptographic Pipeline
    p_bot = FancyBboxPatch((0.03, 0.04), 0.94, 0.36, boxstyle="round,pad=0.004,rounding_size=0.012",
                           facecolor="#0f172a", edgecolor="#a855f7", lw=1.5, ls="--", zorder=1)
    ax.add_patch(p_bot)
    ax.text(0.045, 0.385, "PART B: SECURE READ AUTOMATION & CRYPTOGRAPHIC IoT PIPELINE",
            color="#c084fc", fontsize=9.5, fontweight="bold", va="top")

    _box(ax, 0.05, 0.10, 0.19, 0.22, "Step 1: Manifest Read",
         "OpenCV QR Scanner\n+ PN532 NFC UID\n+ HX711 Mass Check\n(+/- 2.5 kg tolerance)", fc="#2e1065", ec="#c084fc")
    _box(ax, 0.29, 0.10, 0.20, 0.22, "Step 2: Crypto Sign",
         "AES-256-GCM Encrypt\nMonotonic Nonce\nHMAC-SHA256 Digest\n{nonce, payload, hmac}", fc="#172554", ec="#38bdf8")
    _box(ax, 0.54, 0.10, 0.19, 0.22, "Step 3: IoT Verify",
         "FastAPI /ws/agv\nConstant-Time HMAC\nReplay Guard Check\nJSONL Audit Persist", fc="#052e16", ec="#22c55e")
    _box(ax, 0.78, 0.10, 0.16, 0.22, "Step 4: Live Twin",
         "WSS /ws/dashboard\n3D Digital Twin\nOTP Dispatch API\nLive Telemetry Charts", fc="#431407", ec="#fb923c")

    _arrow(ax, 0.24, 0.21, 0.29, 0.21, "#c084fc", "Verified")
    _arrow(ax, 0.49, 0.21, 0.54, 0.21, "#38bdf8", "WSS TLS")
    _arrow(ax, 0.73, 0.21, 0.78, 0.21, "#22c55e", "Broadcast")

    fig.tight_layout(pad=0.3)
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    fig.savefig(out_path.with_suffix(".svg"), facecolor=fig.get_facecolor())
    plt.close(fig)


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    diag_dir = repo_root / "diagrams"
    diag_dir.mkdir(parents=True, exist_ok=True)
    build_system_architecture(diag_dir / "system_architecture.png")
    build_circuit_schematic(diag_dir / "circuit_schematic.png")
    build_wiring_diagram(diag_dir / "wiring_diagram.png")
    build_security_state_diagram(diag_dir / "security_and_state_flow.png")
    print("Regenerated PNG & SVG diagrams:", sorted(p.name for p in diag_dir.iterdir()))


if __name__ == "__main__":
    main()
