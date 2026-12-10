"""3D Working Simulation Video Generator for the AGV-200 Autonomous Delivery Robot.

Renders an animated 3D perspective scene (using custom vectorized 3D projection +
OpenCV + Pillow) showing:
1. 360-degree 3D CAD inspection with animated spinning LiDAR & glowing status strips.
2. Live autonomous navigation along a warehouse/facility route with real-time 360°
   LiDAR raycasting, dynamic obstacle detection, smooth path rerouting, and rotating
   drive wheels.
3. Secure delivery arrival sequence: NFC + OTP HMAC-SHA256 verification, solenoid lock
   disengagement, 3D cargo lid actuation, 200 kg -> 0 kg payload unload, and live HUD.

Outputs:
- media/agv_3d_working_simulation.mp4 (1280x720 @ 24 fps)
- media/agv_3d_working_preview.gif (640x360 animated preview for GitHub README)
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Face format: (4x3 vertices in local/world coords, BGR color tuple, shade_weight)
Quad = Tuple[np.ndarray, Tuple[int, int, int]]


def _make_box_quads(cx: float, cy: float, cz: float, sx: float, sy: float, sz: float,
                    bgr: Tuple[int, int, int]) -> List[Quad]:
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    v = np.array([
        [cx - hx, cy - hy, cz - hz],
        [cx + hx, cy - hy, cz - hz],
        [cx + hx, cy + hy, cz - hz],
        [cx - hx, cy + hy, cz - hz],
        [cx - hx, cy - hy, cz + hz],
        [cx + hx, cy - hy, cz + hz],
        [cx + hx, cy + hy, cz + hz],
        [cx - hx, cy + hy, cz + hz],
    ], dtype=np.float64)
    idx = [
        [0, 3, 2, 1], [4, 5, 6, 7],
        [0, 1, 5, 4], [2, 3, 7, 6],
        [1, 2, 6, 5], [3, 0, 4, 7],
    ]
    return [(v[f], bgr) for f in idx]


def _make_cyl_quads(cx: float, cy: float, cz: float, r: float, h: float,
                    bgr: Tuple[int, int, int], axis: str = "y",
                    seg: int = 16, spin_angle: float = 0.0) -> List[Quad]:
    quads: List[Quad] = []
    half = h / 2.0

    def pt(ang: float, off: float) -> List[float]:
        a = ang + spin_angle
        ca, sa = r * math.cos(a), r * math.sin(a)
        if axis == "y":
            return [cx + ca, cy + off, cz + sa]
        if axis == "z":
            return [cx + ca, cy + sa, cz + off]
        return [cx + off, cy + ca, cz + sa]

    for i in range(seg):
        a0 = 2.0 * math.pi * i / seg
        a1 = 2.0 * math.pi * (i + 1) / seg
        b0, b1 = pt(a0, -half), pt(a1, -half)
        t0, t1 = pt(a0, half), pt(a1, half)
        # Side quad (highlight spoke every 4th segment on wheels so rotation is visible!)
        c = bgr if (i % 4 != 0) else (min(255, bgr[0] + 45), min(255, bgr[1] + 45), min(255, bgr[2] + 45))
        quads.append((np.array([b0, b1, t1, t0], dtype=np.float64), c))
    # Cap discs approximated as octagons/polygons
    cap_b = np.array([pt(2.0 * math.pi * i / seg, -half) for i in range(seg)], dtype=np.float64)
    cap_t = np.array([pt(2.0 * math.pi * i / seg, half) for i in range(seg)], dtype=np.float64)
    quads.append((cap_b[::-1], bgr))
    quads.append((cap_t, bgr))
    return quads


def _rot_z(pts: np.ndarray, yaw: float) -> np.ndarray:
    c, s = math.cos(yaw), math.sin(yaw)
    r = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    return pts @ r.T


def _build_agv_quads(x: float, y: float, yaw: float, wheel_spin: float,
                     lidar_spin: float, lid_open_rad: float,
                     led_bgr: Tuple[int, int, int], lock_bgr: Tuple[int, int, int]) -> List[Quad]:
    local_quads: List[Quad] = []
    # Main chassis & skirt (meters)
    local_quads += _make_box_quads(0, 0, 0.19, 1.10, 0.75, 0.18, (85, 70, 55))
    local_quads += _make_box_quads(0, 0, 0.08, 1.13, 0.78, 0.055, (32, 30, 28))
    # Status LED strips (BGR)
    local_quads += _make_box_quads(0, 0.382, 0.19, 0.76, 0.015, 0.022, led_bgr)
    local_quads += _make_box_quads(0, -0.382, 0.19, 0.76, 0.015, 0.022, led_bgr)
    local_quads += _make_box_quads(0.558, 0, 0.21, 0.015, 0.54, 0.024, (25, 165, 250))

    # Wheels (rotating!)
    local_quads += _make_cyl_quads(0.0, 0.34, 0.10, 0.10, 0.075, (45, 45, 48), axis="y", seg=16, spin_angle=wheel_spin)
    local_quads += _make_cyl_quads(0.0, 0.345, 0.10, 0.058, 0.082, (165, 175, 185), axis="y", seg=12, spin_angle=wheel_spin)
    local_quads += _make_cyl_quads(0.0, -0.34, 0.10, 0.10, 0.075, (45, 45, 48), axis="y", seg=16, spin_angle=wheel_spin)
    local_quads += _make_cyl_quads(0.0, -0.345, 0.10, 0.058, 0.082, (165, 175, 185), axis="y", seg=12, spin_angle=wheel_spin)

    # 4 Corner Casters
    for cx, cy in [(0.44, 0.29), (0.44, -0.29), (-0.44, 0.29), (-0.44, -0.29)]:
        local_quads += _make_cyl_quads(cx, cy, 0.062, 0.062, 0.045, (40, 42, 46), axis="y", seg=12, spin_angle=wheel_spin * 1.6)

    # Weighing plate & Open-Top Cargo Bay (top face omitted so lid reveals 200kg cargo)
    local_quads += _make_box_quads(-0.04, 0, 0.30, 0.84, 0.66, 0.036, (160, 168, 178))
    cargo_walls = _make_box_quads(-0.045, 0, 0.495, 0.80, 0.62, 0.35, (115, 105, 95))
    local_quads += [cargo_walls[0], cargo_walls[2], cargo_walls[3], cargo_walls[4], cargo_walls[5]]
    # Internal 200kg cargo crate visible when lid opens
    local_quads += _make_box_quads(-0.045, 0, 0.43, 0.64, 0.48, 0.21, (45, 135, 210))

    # Articulated Cargo Lid (hinged at rear edge X=-0.445, Z=0.67)
    lid_quads = _make_box_quads(0.40, 0, 0.016, 0.816, 0.636, 0.032, (185, 192, 200))
    c_l, s_l = math.cos(-lid_open_rad), math.sin(-lid_open_rad)
    rot_y = np.array([[c_l, 0.0, s_l], [0.0, 1.0, 0.0], [-s_l, 0.0, c_l]])
    for qv, qc in lid_quads:
        rq = qv @ rot_y.T + np.array([-0.445, 0.0, 0.67])
        local_quads.append((rq, qc))

    # Front NFC Security Panel & Lock LED
    local_quads += _make_box_quads(0.358, 0, 0.505, 0.016, 0.26, 0.13, (25, 25, 30))
    local_quads += _make_box_quads(0.367, -0.09, 0.505, 0.012, 0.035, 0.035, lock_bgr)

    # Sensor Arch + Spinning LiDAR + Depth Camera
    local_quads += _make_box_quads(0.435, 0.12, 0.345, 0.055, 0.036, 0.13, (170, 178, 188))
    local_quads += _make_box_quads(0.435, -0.12, 0.345, 0.055, 0.036, 0.13, (170, 178, 188))
    local_quads += _make_box_quads(0.435, 0, 0.415, 0.075, 0.29, 0.030, (170, 178, 188))
    local_quads += _make_cyl_quads(0.435, 0, 0.445, 0.048, 0.030, (28, 30, 34), axis="z", seg=14)
    local_quads += _make_cyl_quads(0.435, 0, 0.472, 0.042, 0.024, (240, 195, 30), axis="z", seg=14, spin_angle=lidar_spin)
    local_quads += _make_box_quads(0.470, 0, 0.365, 0.028, 0.12, 0.030, (25, 28, 32))

    # Rear E-Stop Mushroom Button
    local_quads += _make_cyl_quads(-0.47, 0.26, 0.295, 0.034, 0.024, (20, 180, 245), axis="z", seg=12)
    local_quads += _make_cyl_quads(-0.47, 0.26, 0.325, 0.026, 0.028, (35, 35, 235), axis="z", seg=12)

    # Transform to world coordinates
    world_quads: List[Quad] = []
    offset = np.array([x, y, 0.0])
    for qv, qc in local_quads:
        world_quads.append((_rot_z(qv, yaw) + offset, qc))
    return world_quads


def _project_points(pts: np.ndarray, cam_pos: np.ndarray, cam_target: np.ndarray,
                    w: int, h: int, fov_px: float = 980.0) -> Tuple[np.ndarray, np.ndarray]:
    fwd = cam_target - cam_pos
    fwd = fwd / np.linalg.norm(fwd)
    up_world = np.array([0.0, 0.0, 1.0])
    right = np.cross(fwd, up_world)
    right = right / np.linalg.norm(right)
    up = np.cross(right, fwd)

    rel = pts - cam_pos
    cx = rel @ right
    cy = rel @ up
    cz = rel @ fwd
    valid = cz > 0.15
    cz_safe = np.where(valid, cz, 0.15)
    u = w * 0.5 + (cx / cz_safe) * fov_px
    v = h * 0.52 - (cy / cz_safe) * fov_px
    return np.stack([u, v], axis=-1), cz


def _compute_path_pose(u: float) -> Tuple[float, float, float, float]:
    """Smooth warehouse S-curve obstacle-avoidance path from (-3.5, 0) to (3.5, 0)."""
    x = -3.2 + 6.4 * u
    # Smooth Gaussian bump around x=0.0 to avoid crate at (0.0, 0.15)
    y = 1.25 * math.exp(-((x - 0.0) ** 2) / 1.45)
    dx = 6.4
    dy = y * (-2.0 * (x - 0.0) / 1.45) * dx
    yaw = math.atan2(dy, dx)
    # Speed profile (trapezoidal ramp)
    if u < 0.08:
        spd = 1.5 * (u / 0.08)
    elif u > 0.88:
        spd = 1.5 * max(0.0, (1.0 - u) / 0.12)
    else:
        spd = 1.5
    return x, y, yaw, spd


def render_video(mp4_path: Path, gif_path: Path) -> None:
    w, h, fps = 1280, 720, 24
    total_frames = 264  # 11 seconds crisp showcase

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(mp4_path), fourcc, fps, (w, h))

    # Warehouse floor grid lines & static obstacles
    obstacles = [
        (0.0, 0.05, 0.35, 0.70, 0.70, 0.70, (45, 95, 165)),   # Wooden/orange crate to avoid
        (3.85, 0.0, 0.03, 1.3, 1.5, 0.06, (180, 125, 40)),    # Delivery docking zone pad
    ]
    path_samples = [_compute_path_pose(k / 60.0)[:2] for k in range(61)]

    gif_frames: List[Image.Image] = []
    light_dir = np.array([0.45, -0.35, 0.82])
    light_dir /= np.linalg.norm(light_dir)

    try:
        font_title = ImageFont.truetype("arialbd.ttf", 18)
        font_hud = ImageFont.truetype("consola.ttf", 16)
        font_small = ImageFont.truetype("consola.ttf", 14)
    except OSError:
        font_title = ImageFont.load_default()
        font_hud = ImageFont.load_default()
        font_small = ImageFont.load_default()

    for f in range(total_frames):
        t = f / fps
        frame = np.full((h, w, 3), (26, 17, 11), dtype=np.uint8)  # Deep slate BGR #0b111a

        # Determine phase
        if f < 72:
            # Phase 1: 360-deg Hero 3D Model Orbit
            phase_name = "PHASE 1: 3D CAD HARDWARE & SENSOR INSPECTION"
            agv_x, agv_y, agv_yaw, speed = 0.0, 0.0, 0.0, 0.0
            orbit = 0.65 + (f / 72.0) * 2.0 * math.pi
            cam_pos = np.array([2.55 * math.cos(orbit), 2.55 * math.sin(orbit), 1.35])
            cam_target = np.array([0.0, 0.0, 0.32])
            lid_open = 0.38 * max(0.0, math.sin((f / 72.0) * math.pi))
            payload_kg = 200.0
            lock_state = "LOCKED (HMAC-SHA256)"
            led_bgr = (240, 180, 20)  # Cyan
            lock_bgr = (60, 200, 45)
            wheel_spin = f * 0.05
            show_warehouse = False
        elif f < 204:
            # Phase 2: Autonomous Navigation & LiDAR Obstacle Avoidance
            phase_name = "PHASE 2: AUTONOMOUS NAVIGATION & DYNAMIC OBSTACLE AVOIDANCE"
            u = (f - 72) / 132.0
            agv_x, agv_y, agv_yaw, speed = _compute_path_pose(u)
            cam_pos = np.array([agv_x - 2.35, agv_y - 2.25, 1.85])
            cam_target = np.array([agv_x + 0.35, agv_y, 0.30])
            lid_open = 0.0
            payload_kg = 200.0
            lock_state = "LOCKED IN TRANSIT"
            led_bgr = (245, 175, 25) if speed > 0.2 else (25, 170, 245)
            lock_bgr = (40, 40, 230)
            wheel_spin = u * 38.0
            show_warehouse = True
        else:
            # Phase 3: Secure Delivery Arrival, NFC/OTP Unlock & Unload
            phase_name = "PHASE 3: NFC + OTP UNLOCK & 200 KG PAYLOAD DELIVERY"
            p3 = (f - 204) / 60.0
            agv_x, agv_y, agv_yaw, speed = _compute_path_pose(1.0)
            cam_pos = np.array([agv_x + 2.1 * math.cos(0.4 + p3 * 0.7),
                                agv_y - 2.1 * math.sin(0.4 + p3 * 0.7), 1.45])
            cam_target = np.array([agv_x, agv_y, 0.38])
            if p3 < 0.25:
                lid_open = 0.0
                lock_state = "VERIFYING NFC + OTP..."
                led_bgr = (25, 180, 250)  # Amber
                lock_bgr = (25, 180, 250)
                payload_kg = 200.0
            else:
                lid_open = min(0.85, (p3 - 0.25) * 1.9)
                lock_state = "UNLOCKED (AUTHORIZED)"
                led_bgr = (80, 220, 45)  # Green
                lock_bgr = (80, 235, 65)
                payload_kg = 200.0 if p3 < 0.65 else max(0.0, 200.0 * (1.0 - (p3 - 0.65) / 0.30))
            wheel_spin = 38.0
            show_warehouse = True

        # Draw 3D floor grid
        grid_pts = []
        gx_min, gx_max = (-1.5, 1.5) if not show_warehouse else (-4.5, 5.0)
        gy_min, gy_max = (-1.5, 1.5) if not show_warehouse else (-2.5, 3.0)
        for gx in np.arange(gx_min, gx_max + 0.01, 0.5):
            grid_pts.append(([gx, gy_min, 0.0], [gx, gy_max, 0.0]))
        for gy in np.arange(gy_min, gy_max + 0.01, 0.5):
            grid_pts.append(([gx_min, gy, 0.0], [gx_max, gy, 0.0]))

        for p0, p1 in grid_pts:
            uv, cz = _project_points(np.array([p0, p1]), cam_pos, cam_target, w, h)
            if cz[0] > 0.2 and cz[1] > 0.2:
                cv2.line(frame, tuple(uv[0].astype(int)), tuple(uv[1].astype(int)), (50, 38, 28), 1, cv2.LINE_AA)

        # Draw planned A* path in warehouse mode
        if show_warehouse:
            pts3d = np.array([[px, py, 0.02] for px, py in path_samples])
            uv_p, cz_p = _project_points(pts3d, cam_pos, cam_target, w, h)
            for k in range(len(uv_p) - 1):
                if cz_p[k] > 0.2 and cz_p[k + 1] > 0.2:
                    cv2.line(frame, tuple(uv_p[k].astype(int)), tuple(uv_p[k + 1].astype(int)),
                             (120, 230, 80), 3, cv2.LINE_AA)

            # Draw LiDAR rays radiating from AGV mast
            lidar_origin = np.array([agv_x + 0.435 * math.cos(agv_yaw),
                                     agv_y + 0.435 * math.sin(agv_yaw), 0.47])
            for ray_i in range(24):
                ra = agv_yaw + (2.0 * math.pi * ray_i / 24.0) + t * 2.0
                rlen = 2.0
                # Shorten ray if pointing toward crate at (0.0, 0.05)
                dx, dy = math.cos(ra), math.sin(ra)
                oc_x, oc_y = 0.0 - lidar_origin[0], 0.05 - lidar_origin[1]
                proj = oc_x * dx + oc_y * dy
                if 0.0 < proj < 2.2:
                    perp = abs(oc_x * dy - oc_y * dx)
                    if perp < 0.45:
                        rlen = max(0.35, proj - 0.35)
                hit = lidar_origin + np.array([dx * rlen, dy * rlen, -0.10])
                uv_r, cz_r = _project_points(np.array([lidar_origin, hit]), cam_pos, cam_target, w, h)
                if cz_r[0] > 0.2 and cz_r[1] > 0.2:
                    col = (60, 75, 240) if rlen < 1.5 else (180, 140, 30)
                    cv2.line(frame, tuple(uv_r[0].astype(int)), tuple(uv_r[1].astype(int)), col, 1, cv2.LINE_AA)

        # Gather all 3D scene quads (obstacles + AGV)
        scene_quads: List[Quad] = []
        if show_warehouse:
            for ox, oy, oz, sx, sy, sz, obgr in obstacles:
                scene_quads += _make_box_quads(ox, oy, oz, sx, sy, sz, obgr)
        scene_quads += _build_agv_quads(agv_x, agv_y, agv_yaw, wheel_spin, t * 8.0, lid_open, led_bgr, lock_bgr)

        # Painter's algorithm depth sort + directional shading
        render_list = []
        for qv, qbgr in scene_quads:
            uv, cz = _project_points(qv, cam_pos, cam_target, w, h)
            if np.min(cz) <= 0.2:
                continue
            center = np.mean(qv, axis=0)
            dist = float(np.linalg.norm(center - cam_pos))
            v1, v2 = qv[1] - qv[0], qv[2] - qv[0]
            normal = np.cross(v1, v2)
            n_norm = np.linalg.norm(normal)
            if n_norm > 1e-9:
                normal /= n_norm
            shade = 0.45 + 0.55 * abs(float(np.dot(normal, light_dir)))
            shaded = (
                int(min(255, qbgr[0] * shade)),
                int(min(255, qbgr[1] * shade)),
                int(min(255, qbgr[2] * shade)),
            )
            render_list.append((dist, uv.astype(np.int32), shaded))

        render_list.sort(key=lambda item: item[0], reverse=True)
        for _, pts_2d, col in render_list:
            cv2.fillPoly(frame, [pts_2d], col, lineType=cv2.LINE_AA)
            cv2.polylines(frame, [pts_2d], True, (15, 18, 22), 1, lineType=cv2.LINE_AA)

        # HUD Overlay via Pillow for crisp typography
        pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil_img, "RGBA")

        # Top banner
        draw.rectangle([18, 14, w - 18, 66], fill=(10, 15, 28, 215), outline=(56, 189, 248, 200), width=2)
        draw.text((34, 24), f"AGV-200 SECURE AUTONOMOUS DELIVERY ROBOT  |  {phase_name}",
                  fill=(248, 250, 252), font=font_title)

        # Bottom-left live telemetry card
        draw.rectangle([18, h - 160, 460, h - 16], fill=(10, 15, 28, 215), outline=(34, 197, 94, 180), width=2)
        soc = 96.0 - (f / total_frames) * 1.8
        batt_v = 51.2 - (f / total_frames) * 0.2
        obs_dist = max(0.75, math.hypot(agv_x - 0.0, agv_y - 0.05) - 0.55) if show_warehouse else 3.8
        hud_lines = [
            f"VELOCITY   : {speed:4.2f} m/s   POSE: ({agv_x:+5.2f}, {agv_y:+5.2f}) m",
            f"PAYLOAD    : {payload_kg:5.1f} / 200.0 kg (HX711 Verified)",
            f"BATTERY    : {batt_v:4.1f} V  ({soc:4.1f}% SoC | 48V 60Ah)",
            f"LIDAR MIN  : {obs_dist:4.2f} m   E-STOP: ARMED (OK)",
            f"SECURITY   : {lock_state}",
        ]
        for idx, line in enumerate(hud_lines):
            col_txt = (74, 222, 128) if "UNLOCKED" in line or "OK" in line else (226, 232, 240)
            draw.text((32, h - 146 + idx * 25), line, fill=col_txt, font=font_hud)

        # Bottom-right IoT link status
        draw.rectangle([w - 340, h - 92, w - 18, h - 16], fill=(10, 15, 28, 215), outline=(168, 85, 247, 190), width=2)
        draw.text((w - 324, h - 80), "IoT LINK : WSS TLS 1.3 [ONLINE]", fill=(192, 132, 252), font=font_small)
        draw.text((w - 324, h - 58), "CRYPTO   : HMAC-SHA256 + AES-256", fill=(148, 163, 184), font=font_small)
        draw.text((w - 324, h - 36), f"TIME     : T+{t:04.1f}s  FRAME {f+1:03d}/{total_frames}", fill=(56, 189, 248), font=font_small)

        out_bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        writer.write(out_bgr)

        if f % 3 == 0:
            gif_frames.append(pil_img.resize((640, 360), Image.Resampling.LANCZOS))

    writer.release()
    if gif_frames:
        gif_frames[0].save(
            str(gif_path),
            save_all=True,
            append_images=gif_frames[1:],
            duration=125,
            loop=0,
            optimize=True,
        )
    print(f"Rendered 3D working video: {mp4_path} ({total_frames} frames) and preview GIF: {gif_path}")


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    media_dir = repo_root / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    render_video(
        media_dir / "agv_3d_working_simulation.mp4",
        media_dir / "agv_3d_working_preview.gif",
    )


if __name__ == "__main__":
    main()
