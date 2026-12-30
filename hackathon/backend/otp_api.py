"""Standalone Email & SMS OTP endpoints (/api/otp/send and /api/otp/verify)."""

import os
import re
import secrets
import threading
import time
from http import HTTPStatus
from urllib.parse import urlparse

from backend import admin_api, notifications

OTP_TTL_SECONDS = 5 * 60  # 5 minutes
MAX_ATTEMPTS = 3

_LOCK = threading.Lock()
# key -> {"code": str, "expires_at": float, "attempts": int, "email": str, "phone": str}
_OTP_STORE: dict[str, dict] = {}


def _cleanup_expired(now: float) -> None:
    expired = [k for k, v in _OTP_STORE.items() if v["expires_at"] < now]
    for k in expired:
        _OTP_STORE.pop(k, None)


def _normalize_email(email: str) -> str:
    return str(email or "").strip().lower()


def _normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", str(phone or ""))
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return digits if len(digits) == 10 else ""


def _store_key(email: str, phone: str) -> str:
    return f"{email}|{phone}"


def _is_dev_mock() -> bool:
    return os.environ.get("DEV_MOCK_OTP", "true").strip().lower() in ("1", "true", "yes")


def handle_api_request(handler, method: str) -> bool:
    path = urlparse(handler.path).path
    if path == "/api/otp/send" and method == "POST":
        return _handle_send(handler)
    if path == "/api/otp/verify" and method == "POST":
        return _handle_verify(handler)
    return False


def _handle_send(handler) -> bool:
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    email = _normalize_email(data.get("email", ""))
    phone_raw = str(data.get("phone", "")).strip()
    phone = _normalize_phone(phone_raw) if phone_raw else ""

    if not email and not phone_raw:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Provide an email or phone number"})
        return True
    if email and "@" not in email:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Invalid email address"})
        return True
    if phone_raw and not phone:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Invalid 10-digit Indian phone number"})
        return True

    code = f"{secrets.randbelow(900000) + 100000}"
    now = time.time()
    key = _store_key(email, phone)

    with _LOCK:
        _cleanup_expired(now)
        _OTP_STORE[key] = {
            "code": code,
            "expires_at": now + OTP_TTL_SECONDS,
            "attempts": 0,
            "email": email,
            "phone": phone,
        }

    results = {}
    errors = []

    if email:
        sent, mode, send_err = notifications.send_email_otp(email, code)
        if send_err:
            errors.append(send_err)
        elif not sent and mode == "demo":
            if _is_dev_mock():
                print(f"[DEV_MOCK_OTP] Email OTP for {email}: {code} (valid 5 min)")
                results["email"] = "mock"
            else:
                errors.append("Email OTP delivery is not configured (set SMTP_USER and SMTP_PASS in .env)")
        else:
            results["email"] = mode

    if phone:
        sent, mode, send_err = notifications.send_sms_otp(f"+91{phone}", code)
        if send_err:
            errors.append(send_err)
        elif not sent and mode == "demo":
            if _is_dev_mock():
                print(f"[DEV_MOCK_OTP] SMS OTP for +91{phone}: {code} (valid 5 min)")
                results["phone"] = "mock"
            else:
                errors.append("SMS OTP delivery is not configured (set FAST2SMS_API_KEY or TWILIO_* in .env)")
        else:
            results["phone"] = mode

    if errors and not results:
        admin_api._send_json(handler, HTTPStatus.SERVICE_UNAVAILABLE, {"error": "; ".join(errors)})
        return True

    payload = {
        "ok": True,
        "message": "OTP sent successfully",
        "expiresInSeconds": OTP_TTL_SECONDS,
        "delivery": results,
    }
    if errors:
        payload["warnings"] = errors
    admin_api._send_json(handler, HTTPStatus.OK, payload)
    return True


def _handle_verify(handler) -> bool:
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    email = _normalize_email(data.get("email", ""))
    phone_raw = str(data.get("phone", "")).strip()
    phone = _normalize_phone(phone_raw) if phone_raw else ""
    otp = str(data.get("otp", "")).strip()

    if (not email and not phone) or not otp:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "email/phone and otp are required"})
        return True

    key = _store_key(email, phone)
    now = time.time()

    with _LOCK:
        _cleanup_expired(now)
        entry = _OTP_STORE.get(key)
        if not entry:
            admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "OTP expired or not found"})
            return True
        if entry["attempts"] >= MAX_ATTEMPTS:
            _OTP_STORE.pop(key, None)
            admin_api._send_json(
                handler,
                HTTPStatus.TOO_MANY_REQUESTS,
                {"error": "Maximum verification attempts exceeded. Request a new OTP."},
            )
            return True
        if not secrets.compare_digest(entry["code"], otp):
            entry["attempts"] += 1
            remaining = MAX_ATTEMPTS - entry["attempts"]
            if remaining <= 0:
                _OTP_STORE.pop(key, None)
            admin_api._send_json(
                handler,
                HTTPStatus.BAD_REQUEST,
                {"error": "Invalid OTP", "attemptsRemaining": max(0, remaining)},
            )
            return True

        _OTP_STORE.pop(key, None)

    admin_api._send_json(handler, HTTPStatus.OK, {"ok": True, "verified": True, "message": "OTP verified successfully"})
    return True
