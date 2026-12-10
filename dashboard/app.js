// AGV-200 Live IoT Dashboard: Interactive 3D Digital Twin + 2D LiDAR + Real-time Charts
// Supports BOTH live FastAPI WebSocket streaming AND standalone client-side simulation (GitHub Pages).

let backendAvailable = false;
let standaloneSimTimer = null;
let standaloneOtps = {};
const AUTHORIZED_NFC = new Set(["04A23B91", "5A8F12C4"]);

let currentTelem = {
  state: "IDLE",
  pose: { x: 0, y: 0, theta: 0 },
  velocity: { linear_mps: 0, angular_rps: 0 },
  wheels: { left_rpm: 0, right_rpm: 0 },
  payload_kg: 200,
  battery: { voltage_v: 51.4, soc_pct: 96, current_a: 1.6 },
  motor_temp_c: 34.5,
  lidar_min_m: 4.2,
  lidar_scan: Array(36).fill(4.5),
  security: { locked: true, estop: false, tamper: false },
  gps: { lat: 12.9716, lon: 77.5946 },
  path: []
};

const speedHist = [];
const currentHist = [];
let camYaw = 0.65;
let camPitch = 0.42;
let dragging = false;
let lastMouse = { x: 0, y: 0 };
let wheelAngle = 0;

function pushHistory(telem) {
  speedHist.push(telem.velocity?.linear_mps || 0);
  currentHist.push(telem.battery?.current_a || 0);
  if (speedHist.length > 90) speedHist.shift();
  if (currentHist.length > 90) currentHist.shift();
}

async function initTransport() {
  const modeBadge = document.getElementById("mode-badge");
  if (location.protocol === "file:") {
    enableStandaloneMode();
    return;
  }
  try {
    const res = await fetch("./api/health", { cache: "no-store" });
    if (res.ok) {
      backendAvailable = true;
      modeBadge.textContent = "LIVE FASTAPI WSS";
      connectWS();
      return;
    }
  } catch (_) {
    // Fall back to standalone interactive simulator on static hosts (e.g. GitHub Pages)
  }
  enableStandaloneMode();
}

function enableStandaloneMode() {
  backendAvailable = false;
  const modeBadge = document.getElementById("mode-badge");
  modeBadge.textContent = "LIVE BROWSER TWIN";
  logAudit("Standalone Digital Twin ready (no Python backend required)");
  // Auto-start a smooth demo run so visitors immediately see live motion
  startStandaloneSim();
}

function connectWS() {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${location.host}/ws/dashboard`);
  ws.onopen = () => logAudit("WebSocket connected to AGV-200 IoT backend");
  ws.onmessage = (evt) => {
    currentTelem = JSON.parse(evt.data);
    pushHistory(currentTelem);
    updateKPIs();
  };
  ws.onclose = () => {
    if (backendAvailable) setTimeout(connectWS, 2000);
  };
}

function logAudit(msg) {
  const feed = document.getElementById("audit-feed");
  const ts = new Date().toLocaleTimeString();
  feed.innerHTML = `<div>[${ts}] ${msg}</div>` + feed.innerHTML;
}

function updateKPIs() {
  const t = currentTelem;
  document.getElementById("state-badge").textContent = t.state || "IDLE";
  document.getElementById("val-speed").textContent = `${(t.velocity?.linear_mps || 0).toFixed(2)} m/s`;
  document.getElementById("val-rpm").textContent =
    `L: ${(t.wheels?.left_rpm || 0).toFixed(0)} | R: ${(t.wheels?.right_rpm || 0).toFixed(0)} RPM`;
  document.getElementById("val-payload").textContent = `${(t.payload_kg ?? 200).toFixed(1)} kg`;
  document.getElementById("val-batt").textContent = `${(t.battery?.soc_pct ?? 96).toFixed(1)}%`;
  document.getElementById("val-volt").textContent =
    `${(t.battery?.voltage_v ?? 51.4).toFixed(1)} V | ${(t.battery?.current_a ?? 1.6).toFixed(1)} A`;
  document.getElementById("val-lidar").textContent = `${(t.lidar_min_m ?? 4.2).toFixed(2)} m`;
  document.getElementById("val-temp").textContent = `Motor Temp: ${(t.motor_temp_c ?? 34.5).toFixed(1)} °C`;
  document.getElementById("val-gps").textContent =
    `${(t.gps?.lat ?? 12.9716).toFixed(6)}, ${(t.gps?.lon ?? 77.5946).toFixed(6)}`;
  document.getElementById("val-pose").textContent =
    `(${(t.pose?.x ?? 0).toFixed(2)}, ${(t.pose?.y ?? 0).toFixed(2)}) m`;

  const locked = t.security?.locked !== false;
  const pill = document.getElementById("lock-pill");
  const detail = document.getElementById("lock-detail");
  if (t.security?.estop) {
    pill.textContent = "EMERGENCY STOP ENGAGED";
    pill.style.color = "#ef4444";
    detail.textContent = "48V Contactor OPEN | Motors Halted";
  } else if (locked) {
    pill.textContent = "CARGO BAY LOCKED";
    pill.style.color = "#f59e0b";
    detail.textContent = "Solenoid Energized: OFF | Reed: CLOSED";
  } else {
    pill.textContent = "CARGO BAY UNLOCKED (AUTHORIZED)";
    pill.style.color = "#22c55e";
    detail.textContent = "Solenoid Energized: ON | Safe Delivery Ready";
  }
}

function startStandaloneSim() {
  if (standaloneSimTimer) clearInterval(standaloneSimTimer);
  let tick = 0;
  const maxTicks = 85;
  currentTelem.security = { locked: true, estop: false, tamper: false };
  currentTelem.payload_kg = 200.0;
  logAudit("Started 200 kg autonomous delivery simulation");

  standaloneSimTimer = setInterval(() => {
    if (currentTelem.security.estop) return;
    tick += 1;
    const u = Math.min(1.0, tick / maxTicks);
    const x = 10.0 * u;
    const y = 1.45 * Math.exp(-Math.pow((x - 4.0) / 1.5, 2));
    const dy = y * (-2.0 * (x - 4.0) / 2.25);
    const theta = Math.atan2(dy, 1.0);
    const speed = u < 0.1 ? 1.35 * (u / 0.1) : (u > 0.9 ? 1.35 * ((1 - u) / 0.1) : 1.35);
    const rpm = (speed / (2 * Math.PI * 0.1)) * 60;
    const curr = 1.6 + speed * 6.8;
    const soc = Math.max(80, 96.0 - u * 0.12);

    // Simulated 360-deg LiDAR beams hitting obstacle at (4.0, 0.1)
    const scan = Array.from({ length: 36 }, (_, i) => {
      const ang = theta + (i / 36) * Math.PI * 2;
      const dx = Math.cos(ang), dyL = Math.sin(ang);
      const ocx = 4.0 - x, ocy = 0.1 - y;
      const proj = ocx * dx + ocy * dyL;
      if (proj > 0) {
        const perp = Math.abs(ocx * dyL - ocy * dx);
        if (perp < 0.65) return Math.max(0.75, +(proj - 0.55).toFixed(2));
      }
      return 5.5;
    });

    currentTelem = {
      ...currentTelem,
      state: u >= 1.0 ? "ARRIVED_LOCKED" : "NAVIGATING",
      pose: { x, y, theta },
      velocity: { linear_mps: u >= 1.0 ? 0 : speed, angular_rps: dy * 0.3 },
      wheels: { left_rpm: u >= 1.0 ? 0 : rpm, right_rpm: u >= 1.0 ? 0 : rpm },
      battery: { voltage_v: +(46.0 + 5.6 * (soc / 100)).toFixed(2), soc_pct: +soc.toFixed(2), current_a: +curr.toFixed(2) },
      motor_temp_c: +(34.5 + u * 2.2).toFixed(1),
      lidar_min_m: Math.min(...scan),
      lidar_scan: scan,
      gps: { lat: +(12.9716 + y * 9e-6).toFixed(6), lon: +(77.5946 + x * 9e-6).toFixed(6) }
    };
    pushHistory(currentTelem);
    updateKPIs();

    if (tick >= maxTicks) {
      clearInterval(standaloneSimTimer);
      standaloneSimTimer = null;
      logAudit("Arrived at dock DOCK-B4 — awaiting NFC or OTP unlock");
    }
  }, 160);
}

async function startMissionSim() {
  if (!backendAvailable) {
    startStandaloneSim();
    return;
  }
  await fetch("./api/sim/start", { method: "POST" });
  logAudit("Started 200 kg autonomous delivery mission simulation");
}

async function sendCmd(action) {
  const parcelId = document.getElementById("parcel-id").value;
  if (!backendAvailable) {
    if (action === "estop") {
      currentTelem.security.estop = true;
      currentTelem.state = "ESTOP_FAULT";
      currentTelem.velocity = { linear_mps: 0, angular_rps: 0 };
    } else if (action === "reset_estop") {
      currentTelem.security.estop = false;
      currentTelem.state = "IDLE";
    } else if (action === "lock") {
      currentTelem.security.locked = true;
      currentTelem.state = "IDLE";
    }
    updateKPIs();
    logAudit(`Command '${action}' -> ${currentTelem.state}`);
    return;
  }
  const res = await fetch("./api/command", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action, parcel_id: parcelId })
  });
  const data = await res.json();
  logAudit(`Command '${action}' -> ${data.state}`);
}

async function issueOtp() {
  const parcel = document.getElementById("parcel-id").value;
  let otp = "";
  if (!backendAvailable) {
    otp = String(Math.floor(100000 + Math.random() * 900000));
    standaloneOtps[parcel] = otp;
  } else {
    const res = await fetch("./api/security/otp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ parcel_id: parcel })
    });
    const data = await res.json();
    otp = data.otp;
  }
  const banner = document.getElementById("otp-banner");
  banner.textContent = `Issued OTP for ${parcel}: ${otp}`;
  banner.classList.remove("hidden");
  document.getElementById("unlock-token").value = otp;
  logAudit(`Issued one-time unlock OTP for ${parcel}`);
}

async function unlockBay() {
  const parcel = document.getElementById("parcel-id").value;
  const tok = document.getElementById("unlock-token").value.trim();
  if (!backendAvailable) {
    const otpOk = standaloneOtps[parcel] && standaloneOtps[parcel] === tok;
    const nfcOk = AUTHORIZED_NFC.has(tok.toUpperCase());
    if (otpOk || nfcOk) {
      delete standaloneOtps[parcel];
      currentTelem.security.locked = false;
      currentTelem.state = "UNLOCKED_DELIVERY";
      currentTelem.payload_kg = 0.0;
      updateKPIs();
      logAudit(`Unlocked cargo bay for ${parcel} (${nfcOk ? "NFC" : "OTP"})`);
    } else {
      logAudit("UNLOCK DENIED: Invalid OTP or unauthorized NFC UID");
    }
    return;
  }
  const body = tok.length === 6 && /^\d+$/.test(tok)
    ? { action: "unlock", parcel_id: parcel, otp: tok }
    : { action: "unlock", parcel_id: parcel, nfc_uid: tok };
  const res = await fetch("./api/command", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (res.ok) {
    logAudit(`Unlocked cargo bay for ${parcel}`);
  } else {
    const err = await res.json();
    logAudit(`UNLOCK DENIED: ${err.detail}`);
  }
}

// Zero-dependency 3D wireframe+solid projection for the AGV Digital Twin
function render3DTwin() {
  const c = document.getElementById("twin3d");
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  wheelAngle += (currentTelem.velocity?.linear_mps || 0) * 0.14;
  const locked = currentTelem.security?.locked !== false;
  const estop = !!currentTelem.security?.estop;
  const ledCol = estop ? "#ef4444" : (locked ? "#38bdf8" : "#22c55e");

  const proj = (x, y, z) => {
    const cy = Math.cos(camYaw), sy = Math.sin(camYaw);
    const cp = Math.cos(camPitch), sp = Math.sin(camPitch);
    const rx = x * cy - y * sy;
    const ry = x * sy + y * cy;
    const rz = z;
    const fy = ry * cp - rz * sp + 3.0;
    const fz = ry * sp + rz * cp;
    const scale = 340 / Math.max(0.8, fy);
    return [w * 0.5 + rx * scale, h * 0.62 - fz * scale, fy];
  };

  const drawBox = (cx, cy, cz, sx, sy, sz, fill, stroke = "#0f172a") => {
    const hx = sx / 2, hy = sy / 2, hz = sz / 2;
    const pts = [
      [cx - hx, cy - hy, cz - hz], [cx + hx, cy - hy, cz - hz],
      [cx + hx, cy + hy, cz - hz], [cx - hx, cy + hy, cz - hz],
      [cx - hx, cy - hy, cz + hz], [cx + hx, cy - hy, cz + hz],
      [cx + hx, cy + hy, cz + hz], [cx - hx, cy + hy, cz + hz]
    ].map((p) => proj(p[0], p[1], p[2]));
    const faces = [
      [0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]
    ];
    faces.sort((a, b) => {
      const da = a.reduce((s, i) => s + pts[i][2], 0);
      const db = b.reduce((s, i) => s + pts[i][2], 0);
      return db - da;
    });
    for (const f of faces) {
      ctx.beginPath();
      ctx.moveTo(pts[f[0]][0], pts[f[0]][1]);
      for (let k = 1; k < 4; k++) ctx.lineTo(pts[f[k]][0], pts[f[k]][1]);
      ctx.closePath();
      ctx.fillStyle = fill;
      ctx.fill();
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  };

  ctx.strokeStyle = "#162238";
  for (let g = -1.2; g <= 1.21; g += 0.3) {
    const a = proj(g, -1.2, 0), b = proj(g, 1.2, 0);
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    const d = proj(-1.2, g, 0), e = proj(1.2, g, 0);
    ctx.beginPath(); ctx.moveTo(d[0], d[1]); ctx.lineTo(e[0], e[1]); ctx.stroke();
  }

  drawBox(0, 0, 0.17, 1.10, 0.75, 0.18, "#334155", "#64748b");
  drawBox(0, 0.38, 0.17, 0.76, 0.02, 0.025, ledCol, ledCol);
  drawBox(0, -0.38, 0.17, 0.76, 0.02, 0.025, ledCol, ledCol);
  drawBox(0, 0.35, 0.10, 0.20, 0.07, 0.20, "#1e293b", "#94a3b8");
  drawBox(0, -0.35, 0.10, 0.20, 0.07, 0.20, "#1e293b", "#94a3b8");
  const lidZ = locked ? 0.67 : 0.78;
  drawBox(-0.04, 0, 0.48, 0.78, 0.60, 0.34, "#475569", "#94a3b8");
  drawBox(-0.04, 0, lidZ, 0.80, 0.62, 0.03, "#94a3b8", "#e2e8f0");
  drawBox(0.43, 0, 0.37, 0.06, 0.26, 0.12, "#64748b", "#cbd5e1");
  drawBox(0.43, 0, 0.46, 0.08, 0.08, 0.05, "#22d3ee", "#06b6d4");
  drawBox(-0.46, 0.25, 0.30, 0.06, 0.06, 0.05, "#ef4444", "#fca5a5");

  ctx.fillStyle = "#94a3b8";
  ctx.font = "12px Consolas, monospace";
  ctx.fillText(`3D DIGITAL TWIN | Yaw=${(currentTelem.pose?.theta || 0).toFixed(2)} rad | WheelPhase=${(wheelAngle % 6.28).toFixed(1)}`, 12, 20);
}

function renderLidar2D() {
  const c = document.getElementById("lidar2d");
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);
  const cx = w / 2, cy = h / 2;
  const scale = 28;

  ctx.strokeStyle = "#1e293b";
  for (const r of [1, 2, 3, 4, 5]) {
    ctx.beginPath(); ctx.arc(cx, cy, r * scale, 0, Math.PI * 2); ctx.stroke();
  }

  const scan = currentTelem.lidar_scan || Array(36).fill(4.5);
  scan.forEach((dist, idx) => {
    const ang = (idx / scan.length) * Math.PI * 2;
    const rx = cx + Math.cos(ang) * dist * scale;
    const ry = cy - Math.sin(ang) * dist * scale;
    ctx.strokeStyle = dist < 1.2 ? "rgba(239,68,68,0.65)" : "rgba(56,189,248,0.45)";
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(rx, ry); ctx.stroke();
    ctx.fillStyle = dist < 1.2 ? "#ef4444" : "#38bdf8";
    ctx.fillRect(rx - 2, ry - 2, 4, 4);
  });

  ctx.fillStyle = "#22c55e";
  ctx.fillRect(cx - 8, cy - 6, 16, 12);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "12px Consolas, monospace";
  ctx.fillText("360° RPLIDAR S2 LIVE SCAN (m)", 10, 20);
}

function renderChart() {
  const c = document.getElementById("telemetry-chart");
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  ctx.strokeStyle = "#1e293b";
  for (let y = 30; y < h; y += 45) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
  }

  const plotLine = (arr, maxVal, color) => {
    if (arr.length < 2) return;
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    arr.forEach((val, idx) => {
      const px = (idx / 89) * (w - 20) + 10;
      const py = h - 20 - (Math.min(maxVal, val) / maxVal) * (h - 50);
      if (idx === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    });
    ctx.stroke();
  };

  plotLine(speedHist, 2.0, "#38bdf8");
  plotLine(currentHist, 20.0, "#f59e0b");

  ctx.fillStyle = "#38bdf8"; ctx.font = "12px Consolas";
  ctx.fillText("— Velocity (0-2.0 m/s)", 14, 18);
  ctx.fillStyle = "#f59e0b";
  ctx.fillText("— Bus Current (0-20 A)", 200, 18);
}

const twinCanvas = document.getElementById("twin3d");
twinCanvas.addEventListener("mousedown", (e) => { dragging = true; lastMouse = { x: e.clientX, y: e.clientY }; });
window.addEventListener("mouseup", () => { dragging = false; });
window.addEventListener("mousemove", (e) => {
  if (!dragging) return;
  camYaw += (e.clientX - lastMouse.x) * 0.01;
  camPitch = Math.max(0.1, Math.min(1.2, camPitch + (e.clientY - lastMouse.y) * 0.01));
  lastMouse = { x: e.clientX, y: e.clientY };
});

function animate() {
  render3DTwin();
  renderLidar2D();
  renderChart();
  requestAnimationFrame(animate);
}

initTransport();
animate();
