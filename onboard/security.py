"""Cryptographic telemetry signing, AES-256-GCM encryption, and NFC/OTP parcel security."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass, field
from typing import Dict, Optional, Set

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


@dataclass
class ParcelAuthorization:
    parcel_id: str
    otp_hash: str
    expires_at: float
    used: bool = False


@dataclass
class AGVSecurityEngine:
    """Provides HMAC-SHA256 frame signing, anti-replay nonces, AES-256-GCM, and OTP/NFC auth."""

    shared_secret: bytes = b"agv200-dev-hmac-secret-key-2026"
    aes_key: bytes = field(default_factory=lambda: hashlib.sha256(b"agv200-aes256-master-key").digest())
    authorized_nfc_uids: Set[str] = field(default_factory=lambda: {"04A23B91", "5A8F12C4"})
    _last_verified_nonce: int = 0
    _active_otps: Dict[str, ParcelAuthorization] = field(default_factory=dict)

    def sign_envelope(self, payload: dict, nonce: Optional[int] = None) -> dict:
        if nonce is None:
            nonce = int(time.time() * 1000)
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        mac_input = f"{nonce}:{canonical}".encode("utf-8")
        signature = hmac.new(self.shared_secret, mac_input, hashlib.sha256).hexdigest()
        return {
            "nonce": nonce,
            "payload": payload,
            "hmac": signature,
        }

    def verify_envelope(self, envelope: dict, enforce_monotonic_nonce: bool = True) -> bool:
        try:
            nonce = int(envelope["nonce"])
            payload = envelope["payload"]
            provided_sig = str(envelope["hmac"])
        except (KeyError, TypeError, ValueError):
            return False

        if enforce_monotonic_nonce and nonce <= self._last_verified_nonce:
            return False

        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        mac_input = f"{nonce}:{canonical}".encode("utf-8")
        expected_sig = hmac.new(self.shared_secret, mac_input, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected_sig, provided_sig):
            return False

        if enforce_monotonic_nonce:
            self._last_verified_nonce = nonce
        return True

    def encrypt_payload(self, plaintext_dict: dict) -> dict:
        aesgcm = AESGCM(self.aes_key)
        iv = os.urandom(12)
        raw = json.dumps(plaintext_dict, separators=(",", ":")).encode("utf-8")
        ct = aesgcm.encrypt(iv, raw, None)
        return {
            "iv": base64.b64encode(iv).decode("ascii"),
            "ciphertext": base64.b64encode(ct).decode("ascii"),
        }

    def decrypt_payload(self, encrypted_blob: dict) -> dict:
        aesgcm = AESGCM(self.aes_key)
        iv = base64.b64decode(encrypted_blob["iv"])
        ct = base64.b64decode(encrypted_blob["ciphertext"])
        raw = aesgcm.decrypt(iv, ct, None)
        return json.loads(raw.decode("utf-8"))

    def issue_delivery_otp(self, parcel_id: str, ttl_seconds: int = 600) -> str:
        otp = f"{secrets.randbelow(1000000):06d}"
        otp_hash = hashlib.sha256(f"{parcel_id}:{otp}".encode("utf-8")).hexdigest()
        self._active_otps[parcel_id] = ParcelAuthorization(
            parcel_id=parcel_id,
            otp_hash=otp_hash,
            expires_at=time.time() + ttl_seconds,
        )
        return otp

    def verify_delivery_otp(self, parcel_id: str, otp: str) -> bool:
        record = self._active_otps.get(parcel_id)
        if not record or record.used or time.time() > record.expires_at:
            return False
        candidate = hashlib.sha256(f"{parcel_id}:{otp}".encode("utf-8")).hexdigest()
        if hmac.compare_digest(candidate, record.otp_hash):
            record.used = True
            return True
        return False

    def verify_nfc_uid(self, uid_hex: str) -> bool:
        return uid_hex.strip().upper() in self.authorized_nfc_uids
