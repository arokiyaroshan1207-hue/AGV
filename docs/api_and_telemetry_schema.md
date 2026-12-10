# IoT REST & WebSocket API Specification — AGV-200

Machine-readable JSON Schema: [telemetry_schema.json](../hardware/telemetry_schema.json)

## 1. REST Endpoints
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the live IoT Command Center web dashboard |
| `GET` | `/api/health` | Health check & active HMAC status |
| `GET` | `/api/telemetry` | Latest verified AGV telemetry & history count |
| `POST` | `/api/telemetry` | Ingest HMAC-SHA256 signed telemetry envelope (`401` on invalid MAC or replayed nonce) |
| `POST` | `/api/security/otp` | Issue a single-use 6-digit parcel delivery OTP (`{"parcel_id": "PKG-200-A1"}`) |
| `POST` | `/api/command` | Dispatch `estop`, `reset_estop`, `lock`, or `unlock` (requires valid `otp` or `nfc_uid`) |
| `POST` | `/api/sim/start` | Launch live autonomous 200 kg mission simulation streaming to all dashboard clients |

## 2. WebSocket Streams
- **`WS /ws/agv`**: Bidirectional link for onboard compute / robot hardware. Expects `{nonce, payload, hmac}` JSON envelopes and replies `{"ack": true}` or `{"ack": false, "error": "..."}`.
- **`WS /ws/dashboard`**: Live broadcast feed pushing verified telemetry JSON to all connected browser dashboards for 3D Digital Twin, 2D LiDAR, and chart updates.
