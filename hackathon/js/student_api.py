"""REST API handler for Graminova AI Student & Course endpoints."""

import json
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from urllib.parse import urlparse

from backend import admin_api, db


def _require_student(handler) -> dict | None:
    token = admin_api._extract_token(handler)
    student = db.get_session_student(token)
    if not student:
        admin_api._send_json(handler, HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
        return None
    return student


def handle_api_request(handler, method: str) -> bool:
    """Handle student/course /api/* routes. Returns True if handled."""
    path = urlparse(handler.path).path

    if path == "/api/auth/register" and method == "POST":
        return _handle_register(handler)

    if path == "/api/auth/login" and method == "POST":
        return _handle_login(handler)

    if path == "/api/auth/logout" and method == "POST":
        return _handle_logout(handler)

    if path == "/api/auth/me" and method == "GET":
        student = _require_student(handler)
        if student:
            admin_api._send_json(handler, HTTPStatus.OK, {"student": student})
        return True

    if path == "/api/courses" and method == "GET":
        return _handle_list_courses(handler)

    if path == "/api/student/state" and method == "GET":
        return _handle_get_state(handler)

    if path == "/api/student/profile" and method == "PUT":
        return _handle_update_profile(handler)

    if path == "/api/student/enroll" and method == "POST":
        return _handle_enroll(handler)

    if path == "/api/student/progress" and method == "POST":
        return _handle_progress(handler)

    if path == "/api/student/quiz" and method == "POST":
        return _handle_quiz(handler)

    if path == "/api/student/downloads" and method == "GET":
        return _handle_get_downloads(handler)

    if path == "/api/student/downloads" and method == "POST":
        return _handle_set_download(handler)

    if path == "/api/student/otp/send" and method == "POST":
        return _handle_send_otp(handler)

    if path == "/api/student/otp/verify" and method == "POST":
        return _handle_verify_otp(handler)

    return False


def _handle_register(handler) -> bool:
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    name = str(data.get("name", "")).strip()
    identifier = str(data.get("email", "")).strip()
    phone = str(data.get("phone", "")).strip()
    location = str(data.get("location", "")).strip()
    school = str(data.get("school", "")).strip()
    password = str(data.get("password", ""))
    if not name or not identifier or len(password) < 4:
        admin_api._send_json(
            handler,
            HTTPStatus.BAD_REQUEST,
            {"error": "Name, valid email/Student ID, and password (min 4 chars) are required"},
        )
        return True

    email = identifier.lower() if "@" in identifier else f"{identifier.lower()}@student.local"

    now = admin_api._utc_now_iso()
    try:
        with db.get_connection() as conn:
            student_id = db.generate_student_id(conn) if "@" in identifier else identifier.upper()
            cur = conn.execute(
                """
                INSERT INTO users (name, email, student_id, phone, location, school, role, status, enrolled_courses, created_at, password_hash)
                VALUES (?, ?, ?, ?, ?, ?, 'student', 'active', 0, ?, ?)
                """,
                (name, email, student_id, phone, location, school, now, db.hash_password(password)),
            )
            user_id = cur.lastrowid
            conn.execute(
                "INSERT INTO user_preferences (user_id) VALUES (?)",
                (user_id,),
            )
            conn.commit()
    except sqlite3.IntegrityError:
        admin_api._send_json(handler, HTTPStatus.CONFLICT, {"error": "Email already registered"})
        return True

    token = db.create_student_session(user_id)
    student = db.get_session_student(token)
    admin_api._send_json(
        handler,
        HTTPStatus.CREATED,
        {"token": token, "student": student},
    )
    return True


def _handle_login(handler) -> bool:
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    email = str(data.get("email", "")).strip()
    password = str(data.get("password", ""))
    if not email or not password:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Email/Student ID and password are required"})
        return True

    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT id, password_hash, status FROM users WHERE LOWER(email) = ? OR UPPER(student_id) = ?",
            (email.lower(), email.upper()),
        ).fetchone()

    if not row or not row["password_hash"] or not db.verify_password(password, row["password_hash"]):
        admin_api._send_json(handler, HTTPStatus.UNAUTHORIZED, {"error": "Invalid email or password"})
        return True

    if row["status"] != "active":
        admin_api._send_json(handler, HTTPStatus.FORBIDDEN, {"error": "Account is inactive"})
        return True

    token = db.create_student_session(row["id"])
    student = db.get_session_student(token)
    admin_api._send_json(handler, HTTPStatus.OK, {"token": token, "student": student})
    return True


def _handle_logout(handler) -> bool:
    token = admin_api._extract_token(handler)
    if token:
        db.delete_student_session(token)
    admin_api._send_json(handler, HTTPStatus.OK, {"ok": True})
    return True


def _handle_send_otp(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    channel = str(data.get("channel", "")).strip().lower()
    if channel not in ("email", "phone"):
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "channel must be 'email' or 'phone'"})
        return True

    target = student["email"] if channel == "email" else student["phone"]
    if not target:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": f"No {channel} set on profile"})
        return True

    code = f"{secrets.randbelow(900000) + 100000}"
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=10)
    with db.get_connection() as conn:
        conn.execute("DELETE FROM otp_codes WHERE user_id = ? AND channel = ?", (student["id"], channel))
        conn.execute(
            """
            INSERT INTO otp_codes (user_id, channel, target, code, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (student["id"], channel, target, code, expires.isoformat(), now.isoformat()),
        )
        conn.commit()

    admin_api._send_json(
        handler,
        HTTPStatus.OK,
        {"ok": True, "channel": channel, "target": target, "demoOtp": code},
    )
    return True


def _handle_verify_otp(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    channel = str(data.get("channel", "")).strip().lower()
    code = str(data.get("code", "")).strip()
    if channel not in ("email", "phone") or not code:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "channel and code are required"})
        return True

    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT id, code, expires_at FROM otp_codes WHERE user_id = ? AND channel = ? ORDER BY id DESC LIMIT 1",
            (student["id"], channel),
        ).fetchone()
        if not row or row["code"] != code:
            admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Invalid OTP code"})
            return True
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "OTP code expired"})
            return True

        col = "email_verified" if channel == "email" else "phone_verified"
        conn.execute(f"UPDATE users SET {col} = 1 WHERE id = ?", (student["id"],))
        conn.execute("DELETE FROM otp_codes WHERE user_id = ? AND channel = ?", (student["id"], channel))
        conn.commit()

    updated = db.get_session_student(admin_api._extract_token(handler))
    admin_api._send_json(handler, HTTPStatus.OK, {"ok": True, "student": updated})
    return True


def _handle_get_downloads(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    state = db.get_student_state(student["id"])
    packs = json.loads(state["offlinePacksJson"])
    courses = [c for c in db.list_courses() if c["id"] in packs]
    admin_api._send_json(handler, HTTPStatus.OK, {"offlinePacks": packs, "courses": courses})
    return True


def _handle_set_download(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    course_id = str(data.get("courseId", "")).strip()
    if not course_id:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "courseId is required"})
        return True

    state = db.get_student_state(student["id"])
    packs = json.loads(state["offlinePacksJson"])
    if "saved" in data:
        should_save = bool(data.get("saved"))
    else:
        should_save = course_id not in packs

    if should_save and course_id not in packs:
        packs.append(course_id)
    elif not should_save and course_id in packs:
        packs = [cid for cid in packs if cid != course_id]

    with db.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO user_preferences (user_id, offline_packs_json, low_data_mode, whatsapp_lite)
            VALUES (?, ?, 0, 0)
            ON CONFLICT(user_id) DO UPDATE SET offline_packs_json = excluded.offline_packs_json
            """,
            (student["id"], json.dumps(packs)),
        )
        conn.commit()

    admin_api._send_json(
        handler,
        HTTPStatus.OK,
        {"ok": True, "courseId": course_id, "saved": should_save, "offlinePacks": packs},
    )
    return True


def _handle_list_courses(handler) -> bool:
    with db.get_connection() as conn:
        rows = conn.execute(
            "SELECT id, title, category, level, duration, instructor, description, status FROM courses WHERE status = 'published' ORDER BY id ASC"
        ).fetchall()
    admin_api._send_json(handler, HTTPStatus.OK, {"courses": [dict(r) for r in rows]})
    return True


def _handle_get_state(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    state = db.get_student_state(student["id"])
    admin_api._send_json(
        handler,
        HTTPStatus.OK,
        {
            "student": student,
            "enrolledIds": state["enrolledIds"],
            "completedLessons": state["completedLessons"],
            "quizScores": state["quizScores"],
            "offlinePacks": json.loads(state["offlinePacksJson"]),
            "lowDataMode": state["lowDataMode"],
            "whatsappLite": state["whatsappLite"],
            "skillGapResult": json.loads(state["skillGapJson"]),
        },
    )
    return True


def _handle_update_profile(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    allowed = {
        "name": str(data.get("name", student["name"])).strip() or student["name"],
        "email": str(data.get("email", student["email"])).strip().lower() or student["email"],
        "phone": str(data.get("phone", student["phone"])).strip(),
        "location": str(data.get("location", student["location"])).strip(),
        "school": str(data.get("school", student["school"])).strip(),
        "language": str(data.get("language", student["language"])).strip(),
        "bio": str(data.get("bio", student["bio"])).strip(),
    }
    with db.get_connection() as conn:
        conn.execute(
            """
            UPDATE users
            SET name = ?, email = ?, phone = ?, location = ?, school = ?, language = ?, bio = ?
            WHERE id = ?
            """,
            (
                allowed["name"],
                allowed["email"],
                allowed["phone"],
                allowed["location"],
                allowed["school"],
                allowed["language"],
                allowed["bio"],
                student["id"],
            ),
        )
        conn.commit()

    updated = db.get_session_student(admin_api._extract_token(handler))
    admin_api._send_json(handler, HTTPStatus.OK, {"student": updated})
    return True


def _handle_enroll(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    course_id = str(data.get("courseId", "")).strip()
    if not course_id:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "courseId is required"})
        return True

    enrolled = bool(data.get("enrolled", True))
    now = admin_api._utc_now_iso()
    with db.get_connection() as conn:
        if enrolled:
            conn.execute(
                "INSERT OR IGNORE INTO enrollments (user_id, course_id, enrolled_at) VALUES (?, ?, ?)",
                (student["id"], course_id, now),
            )
        else:
            conn.execute(
                "DELETE FROM enrollments WHERE user_id = ? AND course_id = ?",
                (student["id"], course_id),
            )
        count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM enrollments WHERE user_id = ?",
            (student["id"],),
        ).fetchone()["cnt"]
        conn.execute("UPDATE users SET enrolled_courses = ? WHERE id = ?", (count, student["id"]))
        conn.commit()

    admin_api._send_json(handler, HTTPStatus.OK, {"ok": True, "enrolledCourses": count})
    return True


def _handle_progress(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    course_id = str(data.get("courseId", "")).strip()
    lesson_index = data.get("lessonIndex")
    if not course_id or not isinstance(lesson_index, int) or lesson_index < 0:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Valid courseId and lessonIndex are required"})
        return True

    done = bool(data.get("done", True))
    now = admin_api._utc_now_iso()
    with db.get_connection() as conn:
        if done:
            conn.execute(
                "INSERT OR IGNORE INTO lesson_progress (user_id, course_id, lesson_index, completed_at) VALUES (?, ?, ?, ?)",
                (student["id"], course_id, lesson_index, now),
            )
        else:
            conn.execute(
                "DELETE FROM lesson_progress WHERE user_id = ? AND course_id = ? AND lesson_index = ?",
                (student["id"], course_id, lesson_index),
            )
        conn.commit()

    admin_api._send_json(handler, HTTPStatus.OK, {"ok": True})
    return True


def _handle_send_otp(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    channel = str(data.get("channel", "")).strip().lower()
    if channel not in ("email", "phone"):
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "channel must be 'email' or 'phone'"})
        return True

    target = student["email"] if channel == "email" else student["phone"]
    if not target:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": f"No {channel} set on profile"})
        return True

    code = f"{secrets.randbelow(900000) + 100000}"
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=10)
    with db.get_connection() as conn:
        conn.execute("DELETE FROM otp_codes WHERE user_id = ? AND channel = ?", (student["id"], channel))
        conn.execute(
            """
            INSERT INTO otp_codes (user_id, channel, target, code, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (student["id"], channel, target, code, expires.isoformat(), now.isoformat()),
        )
        conn.commit()

    admin_api._send_json(
        handler,
        HTTPStatus.OK,
        {"ok": True, "channel": channel, "target": target, "demoOtp": code},
    )
    return True


def _handle_verify_otp(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    channel = str(data.get("channel", "")).strip().lower()
    code = str(data.get("code", "")).strip()
    if channel not in ("email", "phone") or not code:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "channel and code are required"})
        return True

    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT id, code, expires_at FROM otp_codes WHERE user_id = ? AND channel = ? ORDER BY id DESC LIMIT 1",
            (student["id"], channel),
        ).fetchone()
        if not row or row["code"] != code:
            admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Invalid OTP code"})
            return True
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "OTP code expired"})
            return True

        col = "email_verified" if channel == "email" else "phone_verified"
        conn.execute(f"UPDATE users SET {col} = 1 WHERE id = ?", (student["id"],))
        conn.execute("DELETE FROM otp_codes WHERE user_id = ? AND channel = ?", (student["id"], channel))
        conn.commit()

    updated = db.get_session_student(admin_api._extract_token(handler))
    admin_api._send_json(handler, HTTPStatus.OK, {"ok": True, "student": updated})
    return True


def _handle_get_downloads(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    state = db.get_student_state(student["id"])
    packs = json.loads(state["offlinePacksJson"])
    courses = [c for c in db.list_courses() if c["id"] in packs]
    admin_api._send_json(handler, HTTPStatus.OK, {"offlinePacks": packs, "courses": courses})
    return True


def _handle_set_download(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    course_id = str(data.get("courseId", "")).strip()
    if not course_id:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "courseId is required"})
        return True

    state = db.get_student_state(student["id"])
    packs = json.loads(state["offlinePacksJson"])
    if "saved" in data:
        should_save = bool(data.get("saved"))
    else:
        should_save = course_id not in packs

    if should_save and course_id not in packs:
        packs.append(course_id)
    elif not should_save and course_id in packs:
        packs = [cid for cid in packs if cid != course_id]

    with db.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO user_preferences (user_id, offline_packs_json, low_data_mode, whatsapp_lite)
            VALUES (?, ?, 0, 0)
            ON CONFLICT(user_id) DO UPDATE SET offline_packs_json = excluded.offline_packs_json
            """,
            (student["id"], json.dumps(packs)),
        )
        conn.commit()

    admin_api._send_json(
        handler,
        HTTPStatus.OK,
        {"ok": True, "courseId": course_id, "saved": should_save, "offlinePacks": packs},
    )
    return True


def _handle_quiz(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    course_id = str(data.get("courseId", "")).strip()
    score = data.get("score")
    if not course_id or not isinstance(score, int) or not (0 <= score <= 100):
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Valid courseId and score (0-100) are required"})
        return True

    now = admin_api._utc_now_iso()
    with db.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO quiz_scores (user_id, course_id, score, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, course_id) DO UPDATE SET
                score = MAX(quiz_scores.score, excluded.score),
                updated_at = excluded.updated_at
            """,
            (student["id"], course_id, score, now),
        )
        conn.commit()

    admin_api._send_json(handler, HTTPStatus.OK, {"ok": True})
    return True


def _handle_send_otp(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    channel = str(data.get("channel", "")).strip().lower()
    if channel not in ("email", "phone"):
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "channel must be 'email' or 'phone'"})
        return True

    target = student["email"] if channel == "email" else student["phone"]
    if not target:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": f"No {channel} set on profile"})
        return True

    code = f"{secrets.randbelow(900000) + 100000}"
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=10)
    with db.get_connection() as conn:
        conn.execute("DELETE FROM otp_codes WHERE user_id = ? AND channel = ?", (student["id"], channel))
        conn.execute(
            """
            INSERT INTO otp_codes (user_id, channel, target, code, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (student["id"], channel, target, code, expires.isoformat(), now.isoformat()),
        )
        conn.commit()

    admin_api._send_json(
        handler,
        HTTPStatus.OK,
        {"ok": True, "channel": channel, "target": target, "demoOtp": code},
    )
    return True


def _handle_verify_otp(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    channel = str(data.get("channel", "")).strip().lower()
    code = str(data.get("code", "")).strip()
    if channel not in ("email", "phone") or not code:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "channel and code are required"})
        return True

    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT id, code, expires_at FROM otp_codes WHERE user_id = ? AND channel = ? ORDER BY id DESC LIMIT 1",
            (student["id"], channel),
        ).fetchone()
        if not row or row["code"] != code:
            admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Invalid OTP code"})
            return True
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "OTP code expired"})
            return True

        col = "email_verified" if channel == "email" else "phone_verified"
        conn.execute(f"UPDATE users SET {col} = 1 WHERE id = ?", (student["id"],))
        conn.execute("DELETE FROM otp_codes WHERE user_id = ? AND channel = ?", (student["id"], channel))
        conn.commit()

    updated = db.get_session_student(admin_api._extract_token(handler))
    admin_api._send_json(handler, HTTPStatus.OK, {"ok": True, "student": updated})
    return True


def _handle_get_downloads(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    state = db.get_student_state(student["id"])
    packs = json.loads(state["offlinePacksJson"])
    courses = [c for c in db.list_courses() if c["id"] in packs]
    admin_api._send_json(handler, HTTPStatus.OK, {"offlinePacks": packs, "courses": courses})
    return True


def _handle_set_download(handler) -> bool:
    student = _require_student(handler)
    if not student:
        return True
    data, err = admin_api._read_json_body(handler)
    if err:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    course_id = str(data.get("courseId", "")).strip()
    if not course_id:
        admin_api._send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "courseId is required"})
        return True

    state = db.get_student_state(student["id"])
    packs = json.loads(state["offlinePacksJson"])
    if "saved" in data:
        should_save = bool(data.get("saved"))
    else:
        should_save = course_id not in packs

    if should_save and course_id not in packs:
        packs.append(course_id)
    elif not should_save and course_id in packs:
        packs = [cid for cid in packs if cid != course_id]

    with db.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO user_preferences (user_id, offline_packs_json, low_data_mode, whatsapp_lite)
            VALUES (?, ?, 0, 0)
            ON CONFLICT(user_id) DO UPDATE SET offline_packs_json = excluded.offline_packs_json
            """,
            (student["id"], json.dumps(packs)),
        )
        conn.commit()

    admin_api._send_json(
        handler,
        HTTPStatus.OK,
        {"ok": True, "courseId": course_id, "saved": should_save, "offlinePacks": packs},
    )
    return True
