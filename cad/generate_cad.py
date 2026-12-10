"""Parametric 3D CAD generator for the AGV-200 Secure Autonomous Delivery Robot.

Generates:
- cad/agv_200_assembly.stl (Binary STL mesh in millimeters)
- cad/agv_200_assembly.obj + .mtl (Multi-material colored 3D mesh)
- media/agv_cad_orthographic.png (4-view engineering CAD blueprint)
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import List, Tuple

import matplotlib.pyplot as plt
import numpy as np

Vec3 = Tuple[float, float, float]
Tri = Tuple[Vec3, Vec3, Vec3]


def _box_tris(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float) -> List[Tri]:
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    v = [
        (cx - hx, cy - hy, cz - hz),
        (cx + hx, cy - hy, cz - hz),
        (cx + hx, cy + hy, cz - hz),
        (cx - hx, cy + hy, cz - hz),
        (cx - hx, cy - hy, cz + hz),
        (cx + hx, cy - hy, cz + hz),
        (cx + hx, cy + hy, cz + hz),
        (cx - hx, cy + hy, cz + hz),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2),  # bottom
        (4, 5, 6), (4, 6, 7),  # top
        (0, 1, 5), (0, 5, 4),  # front (-y)
        (2, 3, 7), (2, 7, 6),  # back (+y)
        (1, 2, 6), (1, 6, 5),  # right (+x)
        (3, 0, 4), (3, 4, 7),  # left (-x)
    ]
    return [(v[a], v[b], v[c]) for a, b, c in faces]


def _cyl_tris(cx: float, cy: float, cz: float, radius: float, height: float,
              axis: str = "z", segments: int = 28) -> List[Tri]:
    tris: List[Tri] = []
    half = height / 2.0

    def pt(angle: float, offset: float) -> Vec3:
        ca, sa = radius * math.cos(angle), radius * math.sin(angle)
        if axis == "z":
            return (cx + ca, cy + sa, cz + offset)
        if axis == "y":
            return (cx + ca, cy + offset, cz + sa)
        return (cx + offset, cy + ca, cz + sa)

    c_bot = pt(0.0, -half)
    c_top = pt(0.0, half)
    if axis == "z":
        c_bot, c_top = (cx, cy, cz - half), (cx, cy, cz + half)
    elif axis == "y":
        c_bot, c_top = (cx, cy - half, cz), (cx, cy + half, cz)
    else:
        c_bot, c_top = (cx - half, cy, cz), (cx + half, cy, cz)

    for i in range(segments):
        a0 = 2.0 * math.pi * i / segments
        a1 = 2.0 * math.pi * ((i + 1) % segments) / segments
        b0, b1 = pt(a0, -half), pt(a1, -half)
        t0, t1 = pt(a0, half), pt(a1, half)
        tris.append((b0, t0, t1))
        tris.append((b0, t1, b1))
        tris.append((c_bot, b1, b0))
        tris.append((c_top, t0, t1))
    return tris


def build_agv_parts() -> List[Tuple[str, str, List[Tri]]]:
    """Return list of (part_name, material_name, triangles) in mm."""
    parts: List[Tuple[str, str, List[Tri]]] = []

    # Ground Z = 0. Wheel radius = 100mm -> axle at Z = 100mm.
    # Main lower chassis deck: 1100 x 750 x 180 mm (Z: 100..280)
    parts.append(("chassis_body", "dark_slate", _box_tris(0, 0, 190, 1100, 750, 180)))
    # Lower bumper skirt: 1130 x 780 x 55 mm (Z: 55..110)
    parts.append(("bumper_skirt", "matte_black", _box_tris(0, 0, 82.5, 1130, 780, 55)))
    # LED status accent strips (left & right)
    parts.append(("led_strip_left", "cyan_led", _box_tris(0, 382, 190, 760, 12, 18)))
    parts.append(("led_strip_right", "cyan_led", _box_tris(0, -382, 190, 760, 12, 18)))
    parts.append(("led_front_amber", "amber_led", _box_tris(556, 0, 210, 12, 540, 20)))

    # 2x 200mm Drive Wheels at X=0, Y=+-340, Z=100
    parts.append(("wheel_drive_left", "pu_tire", _cyl_tris(0, 340, 100, 100, 75, axis="y", segments=32)))
    parts.append(("hub_drive_left", "brushed_alu", _cyl_tris(0, 345, 100, 58, 80, axis="y", segments=24)))
    parts.append(("wheel_drive_right", "pu_tire", _cyl_tris(0, -340, 100, 100, 75, axis="y", segments=32)))
    parts.append(("hub_drive_right", "brushed_alu", _cyl_tris(0, -345, 100, 58, 80, axis="y", segments=24)))

    # 4x Corner Swivel Casters (125mm diameter -> R=62.5mm, Z=62.5)
    for idx, (cx, cy) in enumerate([(440, 290), (440, -290), (-440, 290), (-440, -290)]):
        parts.append((f"caster_wheel_{idx}", "pu_tire", _cyl_tris(cx, cy, 62.5, 62.5, 45, axis="y", segments=24)))
        parts.append((f"caster_fork_{idx}", "brushed_alu", _box_tris(cx, cy, 98, 70, 55, 45)))

    # Load-cell weighing sub-frame (Z: 280..320)
    parts.append(("weigh_deck", "brushed_alu", _box_tris(-40, 0, 300, 840, 660, 36)))

    # 200kg Secure Cargo Bay (800 x 620 x 360 mm, centered X=-45, Z: 320..680)
    parts.append(("cargo_enclosure", "cargo_grey", _box_tris(-45, 0, 495, 800, 620, 350)))
    parts.append(("cargo_lid", "brushed_alu", _box_tris(-45, 0, 682, 816, 636, 32)))
    # Front NFC & Keypad security panel on cargo bay (+X face at X=355)
    parts.append(("nfc_security_panel", "matte_black", _box_tris(358, 0, 505, 16, 260, 130)))
    parts.append(("lock_status_led", "green_led", _cyl_tris(365, -90, 505, 12, 10, axis="x", segments=16)))

    # Front Sensor Arch / Mast (+X side at X=435)
    parts.append(("sensor_arch_left", "brushed_alu", _box_tris(435, 120, 345, 55, 36, 130)))
    parts.append(("sensor_arch_right", "brushed_alu", _box_tris(435, -120, 345, 55, 36, 130)))
    parts.append(("sensor_arch_top", "brushed_alu", _box_tris(435, 0, 415, 75, 290, 30)))
    # 360-deg RPLIDAR S2 dome
    parts.append(("lidar_base", "matte_black", _cyl_tris(435, 0, 445, 48, 30, axis="z", segments=28)))
    parts.append(("lidar_turret", "cyan_led", _cyl_tris(435, 0, 472, 42, 24, axis="z", segments=28)))
    # RealSense D435i Stereo Camera
    parts.append(("depth_camera", "matte_black", _box_tris(470, 0, 365, 28, 120, 30)))

    # Rear Emergency Stop Mushroom Button (X=-470, Y=260, Z=305)
    parts.append(("estop_base", "amber_led", _cyl_tris(-470, 260, 295, 34, 24, axis="z", segments=20)))
    parts.append(("estop_button", "red_estop", _cyl_tris(-470, 260, 325, 26, 28, axis="z", segments=20)))

    return parts


def write_stl(parts: List[Tuple[str, str, List[Tri]]], out_path: Path) -> int:
    all_tris = [t for _, _, tris in parts for t in tris]
    with out_path.open("wb") as f:
        header = b"AGV-200 Secure Autonomous Delivery Robot Parametric CAD Mesh"
        f.write(header.ljust(80, b" "))
        f.write(struct.pack("<I", len(all_tris)))
        for p0, p1, p2 in all_tris:
            u = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
            v = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
            nx = u[1] * v[2] - u[2] * v[1]
            ny = u[2] * v[0] - u[0] * v[2]
            nz = u[0] * v[1] - u[1] * v[0]
            norm = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            f.write(struct.pack("<3f", nx / norm, ny / norm, nz / norm))
            f.write(struct.pack("<3f", *p0))
            f.write(struct.pack("<3f", *p1))
            f.write(struct.pack("<3f", *p2))
            f.write(struct.pack("<H", 0))
    return len(all_tris)


def write_obj_mtl(parts: List[Tuple[str, str, List[Tri]]], obj_path: Path, mtl_path: Path) -> None:
    materials = {
        "dark_slate": (0.18, 0.21, 0.26),
        "matte_black": (0.09, 0.10, 0.12),
        "brushed_alu": (0.72, 0.75, 0.79),
        "cargo_grey": (0.36, 0.40, 0.45),
        "pu_tire": (0.12, 0.13, 0.15),
        "cyan_led": (0.10, 0.78, 0.96),
        "amber_led": (0.98, 0.65, 0.10),
        "green_led": (0.15, 0.85, 0.45),
        "red_estop": (0.90, 0.12, 0.15),
    }
    mtl_lines = ["# AGV-200 CAD Materials"]
    for name, (r, g, b) in materials.items():
        mtl_lines += [f"newmtl {name}", f"Kd {r:.3f} {g:.3f} {b:.3f}", "Ks 0.25 0.25 0.25", "Ns 64.0", ""]
    mtl_path.write_text("\n".join(mtl_lines), encoding="utf-8")

    obj_lines = [f"mtllib {mtl_path.name}", "# AGV-200 Parametric 3D Assembly (units: mm)"]
    v_idx = 1
    for part_name, mat_name, tris in parts:
        obj_lines.append(f"o {part_name}")
        obj_lines.append(f"usemtl {mat_name}")
        for p0, p1, p2 in tris:
            obj_lines.append(f"v {p0[0]:.2f} {p0[1]:.2f} {p0[2]:.2f}")
            obj_lines.append(f"v {p1[0]:.2f} {p1[1]:.2f} {p1[2]:.2f}")
            obj_lines.append(f"v {p2[0]:.2f} {p2[1]:.2f} {p2[2]:.2f}")
            obj_lines.append(f"f {v_idx} {v_idx+1} {v_idx+2}")
            v_idx += 3
    obj_path.write_text("\n".join(obj_lines), encoding="utf-8")


def render_orthographic_blueprint(parts: List[Tuple[str, str, List[Tri]]], out_path: Path) -> None:
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    palette = {
        "dark_slate": "#334155",
        "matte_black": "#0f172a",
        "brushed_alu": "#94a3b8",
        "cargo_grey": "#475569",
        "pu_tire": "#1e293b",
        "cyan_led": "#22d3ee",
        "amber_led": "#f59e0b",
        "green_led": "#22c55e",
        "red_estop": "#ef4444",
    }

    fig = plt.figure(figsize=(16, 10), dpi=180)
    fig.patch.set_facecolor("#0b1120")
    fig.suptitle("AGV-200 PARAMETRIC 3D CAD BLUEPRINT & ORTHOGRAPHIC PROJECTIONS (Units: mm)",
                 color="#f8fafc", fontsize=14.5, fontweight="bold", y=0.97)

    views = [
        ("ISOMETRIC 3D CAD VIEW", 24, -42, 1),
        ("TOP PLAN VIEW (1100 x 750 mm)", 90, -90, 2),
        ("SIDE ELEVATION (Length 1130 mm, Height 700 mm)", 0, -90, 3),
        ("FRONT ELEVATION (Width 780 mm, LiDAR & NFC)", 0, 0, 4),
    ]

    for title, elev, azim, sub_idx in views:
        ax = fig.add_subplot(2, 2, sub_idx, projection="3d")
        ax.set_facecolor("#0f172a")
        ax.view_init(elev=elev, azim=azim)
        for _, mat, tris in parts:
            # Skip high-poly cylinder caps slightly for fast clean plotting
            polys = np.array(tris)
            coll = Poly3DCollection(polys, facecolors=palette[mat], edgecolors="#020617",
                                    linewidths=0.12, alpha=0.96)
            ax.add_collection3d(coll)

        ax.set_xlim(-620, 620)
        ax.set_ylim(-500, 500)
        ax.set_zlim(0, 820)
        ax.set_box_aspect((1.24, 1.0, 0.82))
        ax.set_title(title, color="#38bdf8", fontsize=10.5, fontweight="bold", pad=8)
        ax.tick_params(colors="#64748b", labelsize=7)
        ax.xaxis.pane.fill = False
        ax.yaxis.pane.fill = False
        ax.zaxis.pane.fill = False
        ax.grid(color="#1e293b", linestyle="--", linewidth=0.4)

    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_path, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    cad_dir = repo_root / "cad"
    media_dir = repo_root / "media"
    cad_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)

    parts = build_agv_parts()
    tri_count = write_stl(parts, cad_dir / "agv_200_assembly.stl")
    write_obj_mtl(parts, cad_dir / "agv_200_assembly.obj", cad_dir / "agv_200_assembly.mtl")
    render_orthographic_blueprint(parts, media_dir / "agv_cad_orthographic.png")
    print(f"Exported CAD assembly ({tri_count} triangles) to cad/ and media/agv_cad_orthographic.png")


if __name__ == "__main__":
    main()
