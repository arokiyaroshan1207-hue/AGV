"""Generate verified mission telemetry logs and multi-panel output plots."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt

from onboard.agv_agent import export_sample_mission


def plot_mission_telemetry(jsonl_path: Path, out_img: Path) -> None:
    frames = [json.loads(line)["payload"] for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line]

    steps = [f["step"] * 0.2 for f in frames]
    xs = [f["pose"]["x"] for f in frames]
    ys = [f["pose"]["y"] for f in frames]
    speeds = [f["velocity"]["linear_mps"] for f in frames]
    currents = [f["battery"]["current_a"] for f in frames]
    socs = [f["battery"]["soc_pct"] for f in frames]
    weights = [f["payload_kg"] for f in frames]
    path = frames[0]["path"]

    fig, axes = plt.subplots(2, 2, figsize=(14, 9), dpi=160)
    fig.patch.set_facecolor("#0b1120")
    fig.suptitle("AGV-200 MISSION TELEMETRY & SENSOR OUTPUTS (200 kg Autonomous Delivery)",
                 color="#f8fafc", fontsize=14, fontweight="bold", y=0.97)

    for ax in axes.flat:
        ax.set_facecolor("#0f172a")
        ax.tick_params(colors="#cbd5e1", labelsize=8.5)
        ax.grid(color="#1e293b", linestyle="--", linewidth=0.7)
        for sp in ax.spines.values():
            sp.set_color("#334155")

    # Panel 1: 2D Navigation Trajectory + Obstacles
    ax1 = axes[0, 0]
    px, py = zip(*path)
    ax1.plot(px, py, "--", color="#22c55e", lw=1.6, label="A* Global Path")
    ax1.plot(xs, ys, color="#38bdf8", lw=2.4, label="Executed Trajectory")
    for ox, oy, r in [(4.0, 0.1, 0.55), (7.8, -1.2, 0.60)]:
        circ = plt.Circle((ox, oy), r, color="#ef4444", alpha=0.55, label="Obstacle" if ox == 4.0 else None)
        ax1.add_patch(circ)
    ax1.scatter([0, 10], [0, 0], c=["#22c55e", "#f59e0b"], s=70, zorder=5)
    ax1.set_title("Autonomous Obstacle Avoidance Trajectory", color="#38bdf8", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("X Position (m)", color="#94a3b8")
    ax1.set_ylabel("Y Position (m)", color="#94a3b8")
    ax1.legend(facecolor="#0b1120", edgecolor="#334155", labelcolor="#e2e8f0", fontsize=8)
    ax1.set_aspect("equal", adjustable="datalim")

    # Panel 2: Linear Velocity Profile
    ax2 = axes[0, 1]
    ax2.plot(steps, speeds, color="#38bdf8", lw=2.2)
    ax2.fill_between(steps, speeds, color="#38bdf8", alpha=0.18)
    ax2.set_title("Inertia-Limited Velocity Profile (265 kg GVW)", color="#38bdf8", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("Mission Time (s)", color="#94a3b8")
    ax2.set_ylabel("Speed (m/s)", color="#94a3b8")

    # Panel 3: Bus Current & Battery SoC
    ax3 = axes[1, 0]
    ax3.plot(steps, currents, color="#f59e0b", lw=2.0, label="48V Bus Current (A)")
    ax3.set_title("48V 60Ah Battery Load Current", color="#f59e0b", fontsize=10.5, fontweight="bold")
    ax3.set_xlabel("Mission Time (s)", color="#94a3b8")
    ax3.set_ylabel("Current (A)", color="#94a3b8")
    ax3_r = ax3.twinx()
    ax3_r.plot(steps, socs, color="#22c55e", lw=1.8, ls="--", label="SoC (%)")
    ax3_r.set_ylabel("Battery SoC (%)", color="#22c55e")
    ax3_r.tick_params(colors="#22c55e", labelsize=8.5)

    # Panel 4: HX711 Payload Load Cell Reading (200 kg -> 0 kg on OTP unlock)
    ax4 = axes[1, 1]
    ax4.step(steps, weights, where="post", color="#a855f7", lw=2.4)
    ax4.fill_between(steps, weights, step="post", color="#a855f7", alpha=0.2)
    ax4.set_title("HX711 Payload Mass & Secure OTP Unload", color="#c084fc", fontsize=10.5, fontweight="bold")
    ax4.set_xlabel("Mission Time (s)", color="#94a3b8")
    ax4.set_ylabel("Cargo Mass (kg)", color="#94a3b8")
    ax4.set_ylim(-10, 225)

    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_img, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)


def main() -> None:
    jsonl_path = export_sample_mission()
    out_img = jsonl_path.parent / "mission_telemetry_plots.png"
    plot_mission_telemetry(jsonl_path, out_img)
    print(f"Generated {jsonl_path} and {out_img}")


if __name__ == "__main__":
    main()
