"""Automated Parcel Read & Manifest Verification (QR + NFC + Load-Cell Cross-Check).

Implements the 'Read Automation' pipeline for the AGV-200:
1. Generates/reads HMAC-signed QR parcel manifest tags using OpenCV & qrcode.
2. Verifies parcel signature, authorized NFC UID or OTP, and cross-checks
   expected manifest weight against the 4x 100kg HX711 load-cell reading.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import qrcode

from onboard.security import AGVSecurityEngine


@dataclass
class ParcelManifest:
    parcel_id: str
    destination_bay: str
    expected_weight_kg: float
    recipient_nfc_uid: str


@dataclass
class ReadVerificationResult:
    valid: bool
    parcel_id: str
    measured_weight_kg: float
    expected_weight_kg: float
    weight_delta_kg: float
    nfc_authorized: bool
    hmac_verified: bool
    reason: str


class ParcelReadAutomation:
    """Automated QR/NFC parcel manifest reader and 200 kg load-cell verifier."""

    def __init__(
        self,
        security: Optional[AGVSecurityEngine] = None,
        weight_tolerance_kg: float = 2.5,
    ) -> None:
        self.security = security or AGVSecurityEngine()
        self.weight_tolerance_kg = weight_tolerance_kg
        self._detector = cv2.QRCodeDetector()

    def create_signed_qr(self, manifest: ParcelManifest, out_path: Path) -> dict:
        payload = {
            "parcel_id": manifest.parcel_id,
            "destination_bay": manifest.destination_bay,
            "expected_weight_kg": manifest.expected_weight_kg,
            "recipient_nfc_uid": manifest.recipient_nfc_uid,
        }
        envelope = self.security.sign_envelope(payload, nonce=1)
        encoded_str = json.dumps(envelope, separators=(",", ":"))
        qr = qrcode.QRCode(version=None, box_size=8, border=4)
        qr.add_data(encoded_str)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(out_path))
        return envelope

    def decode_qr_image(self, image_path: Path) -> dict:
        img = cv2.imread(str(image_path))
        if img is None:
            raise FileNotFoundError(f"Could not load QR image: {image_path}")
        decoded_text, _, _ = self._detector.detectAndDecode(img)
        if not decoded_text:
            raise ValueError(f"No readable QR manifest found in {image_path}")
        return json.loads(decoded_text)

    def verify_parcel_load(
        self,
        qr_envelope: dict,
        measured_weight_kg: float,
        scanned_nfc_uid: str,
    ) -> ReadVerificationResult:
        hmac_ok = self.security.verify_envelope(qr_envelope, enforce_monotonic_nonce=False)
        payload = qr_envelope.get("payload", {})
        parcel_id = str(payload.get("parcel_id", "UNKNOWN"))
        expected_kg = float(payload.get("expected_weight_kg", 0.0))
        expected_uid = str(payload.get("recipient_nfc_uid", "")).upper()
        delta = abs(measured_weight_kg - expected_kg)

        nfc_ok = (
            scanned_nfc_uid.strip().upper() == expected_uid
            and self.security.verify_nfc_uid(scanned_nfc_uid)
        )

        if not hmac_ok:
            return ReadVerificationResult(
                False, parcel_id, measured_weight_kg, expected_kg, delta, nfc_ok, False,
                "QR manifest HMAC signature invalid",
            )
        if not nfc_ok:
            return ReadVerificationResult(
                False, parcel_id, measured_weight_kg, expected_kg, delta, False, True,
                "NFC badge UID mismatch or unauthorized",
            )
        if delta > self.weight_tolerance_kg:
            return ReadVerificationResult(
                False, parcel_id, measured_weight_kg, expected_kg, delta, True, True,
                f"Weight mismatch ({delta:.2f} kg exceeds +/-{self.weight_tolerance_kg:.1f} kg)",
            )

        return ReadVerificationResult(
            True, parcel_id, measured_weight_kg, expected_kg, round(delta, 3), True, True,
            "QR Manifest + NFC Badge + HX711 Load Weight Verified",
        )


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    out_dir = repo_root / "outputs"
    reader = ParcelReadAutomation()
    manifest = ParcelManifest(
        parcel_id="PKG-200-A1",
        destination_bay="DOCK-B4",
        expected_weight_kg=200.0,
        recipient_nfc_uid="04A23B91",
    )
    qr_path = out_dir / "sample_parcel_qr.png"
    reader.create_signed_qr(manifest, qr_path)
    decoded = reader.decode_qr_image(qr_path)
    res = reader.verify_parcel_load(decoded, measured_weight_kg=199.4, scanned_nfc_uid="04A23B91")
    audit = {
        "qr_image": str(qr_path.relative_to(repo_root)),
        "decoded_manifest": decoded["payload"],
        "verification": res.__dict__,
    }
    (out_dir / "parcel_read_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print("Parcel Read Automation verified:", audit["verification"])


if __name__ == "__main__":
    main()
