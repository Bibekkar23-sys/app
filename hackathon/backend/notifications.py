"""Zero-dependency Email (SMTP) and SMS (Fast2SMS / Twilio) OTP delivery."""

import base64
import json
import os
import re
import smtplib
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage


def send_email_otp(to_email: str, code: str) -> tuple[bool, str, str | None]:
    """Send a 6-digit OTP to the student's registered email via SMTP.

    Returns (sent, mode, error_message).
    """
    host = os.environ.get("SMTP_HOST", "").strip()
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASS", "").strip()
    if not host or not user or not password:
        return False, "demo", None

    port = int(os.environ.get("SMTP_PORT", "587"))
    sender = os.environ.get("SMTP_FROM", user).strip()

    msg = EmailMessage()
    msg["Subject"] = "SkillSetu · Graminova AI — Email Verification OTP"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        f"Your SkillSetu verification OTP is: {code}\n\n"
        "This code is valid for 10 minutes. Do not share it with anyone."
    )

    try:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True, "smtp", None
    except Exception as exc:
        return False, "smtp", f"Email delivery failed: {exc}"


def send_sms_otp(to_phone: str, code: str) -> tuple[bool, str, str | None]:
    """Send a 6-digit OTP via SMS (Fast2SMS for India or Twilio).

    Returns (sent, mode, error_message).
    """
    provider = os.environ.get("SMS_PROVIDER", "").strip().lower()
    fast2sms_key = os.environ.get("FAST2SMS_API_KEY", "").strip()
    if fast2sms_key and provider in ("", "fast2sms"):
        digits = re.sub(r"\D", "", str(to_phone or ""))
        if digits.startswith("91") and len(digits) == 12:
            digits = digits[2:]
        if len(digits) != 10:
            return False, "fast2sms", "Invalid 10-digit Indian phone number for SMS"

        payload = json.dumps(
            {
                "route": "q",
                "message": f"Your SkillSetu verification OTP is {code}. Valid for 10 minutes.",
                "language": "english",
                "numbers": digits,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://www.fast2sms.com/dev/bulkV2",
            data=payload,
            method="POST",
            headers={
                "authorization": fast2sms_key,
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= resp.status < 300:
                    return True, "fast2sms", None
                return False, "fast2sms", f"SMS provider returned HTTP {resp.status}"
        except urllib.error.URLError as exc:
            return False, "fast2sms", f"SMS delivery failed: {exc}"

    sid = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
    token = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
    from_num = (
        os.environ.get("TWILIO_PHONE_NUMBER", "").strip()
        or os.environ.get("TWILIO_FROM_NUMBER", "").strip()
    )
    if sid and token and from_num and provider in ("", "twilio"):
        digits = re.sub(r"\D", "", str(to_phone or ""))
        to_e164 = f"+{digits}" if digits.startswith("91") and len(digits) == 12 else f"+91{digits[-10:]}"
        data = urllib.parse.urlencode(
            {
                "From": from_num,
                "To": to_e164,
                "Body": f"Your SkillSetu verification OTP is {code}. Valid for 10 minutes.",
            }
        ).encode("utf-8")
        auth = base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii")
        req = urllib.request.Request(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            data=data,
            method="POST",
            headers={
                "Authorization": f"Basic {auth}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= resp.status < 300:
                    return True, "twilio", None
                return False, "twilio", f"Twilio returned HTTP {resp.status}"
        except urllib.error.URLError as exc:
            return False, "twilio", f"SMS delivery failed: {exc}"

    return False, "demo", None
