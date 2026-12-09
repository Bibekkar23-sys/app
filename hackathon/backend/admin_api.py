"""REST API handler for Graminova AI Admin Backend."""

import json
import sqlite3
from datetime import datetime, timezone
from http import HTTPStatus
from urllib.parse import urlparse

from backend import db

MAX_BODY_BYTES = 1_048_576  # 1 MB


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _send_json(handler, status: int, payload: dict) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _read_json_body(handler) -> tuple[dict | None, str | None]:
    raw_len = handler.headers.get("Content-Length")
    if not raw_len:
        return {}, None
    try:
        length = int(raw_len)
    except ValueError:
        return None, "Invalid Content-Length header"
    if length < 0 or length > MAX_BODY_BYTES:
        return None, "Request body too large"
    raw = handler.rfile.read(length)
    if not raw:
        return {}, None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "Invalid JSON payload"
    if not isinstance(data, dict):
        return None, "JSON body must be an object"
    return data, None


def _extract_token(handler) -> str:
    auth = handler.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    return ""


def _require_admin(handler) -> dict | None:
    token = _extract_token(handler)
    admin = db.get_session_admin(token)
    if not admin:
        _send_json(handler, HTTPStatus.UNAUTHORIZED, {"error": "Unauthorized"})
        return None
    return admin


def _parse_id(path: str, prefix: str) -> int | None:
    tail = path[len(prefix) :].strip("/")
    if not tail.isdigit():
        return None
    return int(tail)


def handle_api_request(handler, method: str) -> bool:
    """Handle /api/* routes. Returns True if the route was handled."""
    path = urlparse(handler.path).path
    if not path.startswith("/api/"):
        return False

    if path == "/api/health" and method == "GET":
        _send_json(handler, HTTPStatus.OK, {"status": "ok", "service": "graminova-admin-backend"})
        return True

    if path == "/api/admin/login" and method == "POST":
        return _handle_login(handler)

    if path == "/api/admin/logout" and method == "POST":
        return _handle_logout(handler)

    if path == "/api/admin/me" and method == "GET":
        admin = _require_admin(handler)
        if admin:
            _send_json(handler, HTTPStatus.OK, {"admin": admin})
        return True

    if path == "/api/admin/stats" and method == "GET":
        return _handle_stats(handler)

    if path == "/api/admin/logs" and method == "GET":
        return _handle_logs(handler)

    if path == "/api/admin/courses":
        if method == "GET":
            return _handle_list_courses(handler)
        if method == "POST":
            return _handle_create_course(handler)

    if path.startswith("/api/admin/courses/"):
        course_id = _parse_id(path, "/api/admin/courses/")
        if course_id is None:
            _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Invalid course ID"})
            return True
        if method == "PUT":
            return _handle_update_course(handler, course_id)
        if method == "DELETE":
            return _handle_delete_course(handler, course_id)

    if path == "/api/admin/users":
        if method == "GET":
            return _handle_list_users(handler)
        if method == "POST":
            return _handle_create_user(handler)

    if path.startswith("/api/admin/users/"):
        user_id = _parse_id(path, "/api/admin/users/")
        if user_id is None:
            _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Invalid user ID"})
            return True
        if method == "PUT":
            return _handle_update_user(handler, user_id)
        if method == "DELETE":
            return _handle_delete_user(handler, user_id)

    _send_json(handler, HTTPStatus.NOT_FOUND, {"error": "API endpoint not found"})
    return True


def _handle_login(handler) -> bool:
    data, err = _read_json_body(handler)
    if err:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if not username or not password:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "Username and password are required"})
        return True

    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, role FROM admins WHERE username = ?",
            (username,),
        ).fetchone()

    if not row or not db.verify_password(password, row["password_hash"]):
        _send_json(handler, HTTPStatus.UNAUTHORIZED, {"error": "Invalid credentials"})
        return True

    token = db.create_session(row["id"])
    db.log_action(row["username"], "LOGIN", "session", str(row["id"]), "Admin logged in")
    _send_json(
        handler,
        HTTPStatus.OK,
        {
            "token": token,
            "admin": {"id": row["id"], "username": row["username"], "role": row["role"]},
        },
    )
    return True


def _handle_logout(handler) -> bool:
    token = _extract_token(handler)
    admin = db.get_session_admin(token)
    if token:
        db.delete_session(token)
    if admin:
        db.log_action(admin["username"], "LOGOUT", "session", str(admin["id"]), "Admin logged out")
    _send_json(handler, HTTPStatus.OK, {"message": "Logged out"})
    return True


def _handle_stats(handler) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    with db.get_connection() as conn:
        total_courses = conn.execute("SELECT COUNT(*) AS c FROM courses").fetchone()["c"]
        published_courses = conn.execute(
            "SELECT COUNT(*) AS c FROM courses WHERE status = 'published'"
        ).fetchone()["c"]
        total_users = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        active_users = conn.execute(
            "SELECT COUNT(*) AS c FROM users WHERE status = 'active'"
        ).fetchone()["c"]
        recent_logs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, admin_username, action, target_type, target_id, details, created_at "
                "FROM audit_logs ORDER BY id DESC LIMIT 10"
            ).fetchall()
        ]

    _send_json(
        handler,
        HTTPStatus.OK,
        {
            "stats": {
                "total_courses": total_courses,
                "published_courses": published_courses,
                "total_users": total_users,
                "active_users": active_users,
            },
            "recent_logs": recent_logs,
        },
    )
    return True


def _handle_logs(handler) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    with db.get_connection() as conn:
        logs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, admin_username, action, target_type, target_id, details, created_at "
                "FROM audit_logs ORDER BY id DESC LIMIT 100"
            ).fetchall()
        ]
    _send_json(handler, HTTPStatus.OK, {"logs": logs})
    return True


def _handle_list_courses(handler) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    with db.get_connection() as conn:
        courses = [
            dict(r) for r in conn.execute("SELECT * FROM courses ORDER BY id DESC").fetchall()
        ]
    _send_json(handler, HTTPStatus.OK, {"courses": courses})
    return True


def _handle_create_course(handler) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    data, err = _read_json_body(handler)
    if err:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    title = str(data.get("title", "")).strip()
    category = str(data.get("category", "")).strip()
    if not title or not category:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "title and category are required"})
        return True

    level = str(data.get("level", "Beginner")).strip() or "Beginner"
    duration = str(data.get("duration", "4 weeks")).strip() or "4 weeks"
    instructor = str(data.get("instructor", "Graminova Faculty")).strip() or "Graminova Faculty"
    description = str(data.get("description", "")).strip()
    status = str(data.get("status", "published")).strip() or "published"
    now = _utc_now_iso()

    with db.get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO courses (title, category, level, duration, instructor, description, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (title, category, level, duration, instructor, description, status, now, now),
        )
        course_id = cur.lastrowid
        conn.commit()
        course = dict(conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone())

    db.log_action(admin["username"], "CREATE", "course", str(course_id), f"Created course '{title}'")
    _send_json(handler, HTTPStatus.CREATED, {"course": course})
    return True


def _handle_update_course(handler, course_id: int) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    data, err = _read_json_body(handler)
    if err:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    allowed = ("title", "category", "level", "duration", "instructor", "description", "status")
    updates = {k: str(data[k]).strip() for k in allowed if k in data}
    if not updates:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "No valid fields to update"})
        return True

    updates["updated_at"] = _utc_now_iso()
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [course_id]

    with db.get_connection() as conn:
        cur = conn.execute(f"UPDATE courses SET {set_clause} WHERE id = ?", values)
        conn.commit()
        if cur.rowcount == 0:
            _send_json(handler, HTTPStatus.NOT_FOUND, {"error": "Course not found"})
            return True
        course = dict(conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone())

    db.log_action(admin["username"], "UPDATE", "course", str(course_id), f"Updated course #{course_id}")
    _send_json(handler, HTTPStatus.OK, {"course": course})
    return True


def _handle_delete_course(handler, course_id: int) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    with db.get_connection() as conn:
        cur = conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))
        conn.commit()
        if cur.rowcount == 0:
            _send_json(handler, HTTPStatus.NOT_FOUND, {"error": "Course not found"})
            return True

    db.log_action(admin["username"], "DELETE", "course", str(course_id), f"Deleted course #{course_id}")
    _send_json(handler, HTTPStatus.OK, {"deleted": course_id})
    return True


def _handle_list_users(handler) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    with db.get_connection() as conn:
        users = [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY id DESC").fetchall()]
    _send_json(handler, HTTPStatus.OK, {"users": users})
    return True


def _handle_create_user(handler) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    data, err = _read_json_body(handler)
    if err:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    if not name or not email:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "name and email are required"})
        return True

    role = str(data.get("role", "student")).strip() or "student"
    status = str(data.get("status", "active")).strip() or "active"
    try:
        enrolled_courses = int(data.get("enrolled_courses", 0))
    except (TypeError, ValueError):
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "enrolled_courses must be an integer"})
        return True

    try:
        with db.get_connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (name, email, role, status, enrolled_courses, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (name, email, role, status, enrolled_courses, _utc_now_iso()),
            )
            user_id = cur.lastrowid
            conn.commit()
            user = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
    except sqlite3.IntegrityError:
        _send_json(handler, HTTPStatus.CONFLICT, {"error": "A user with this email already exists"})
        return True

    db.log_action(admin["username"], "CREATE", "user", str(user_id), f"Created user '{email}'")
    _send_json(handler, HTTPStatus.CREATED, {"user": user})
    return True


def _handle_update_user(handler, user_id: int) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    data, err = _read_json_body(handler)
    if err:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": err})
        return True

    updates = {}
    for field in ("name", "email", "role", "status"):
        if field in data:
            val = str(data[field]).strip()
            updates[field] = val.lower() if field == "email" else val
    if "enrolled_courses" in data:
        try:
            updates["enrolled_courses"] = int(data["enrolled_courses"])
        except (TypeError, ValueError):
            _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "enrolled_courses must be an integer"})
            return True

    if not updates:
        _send_json(handler, HTTPStatus.BAD_REQUEST, {"error": "No valid fields to update"})
        return True

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [user_id]

    try:
        with db.get_connection() as conn:
            cur = conn.execute(f"UPDATE users SET {set_clause} WHERE id = ?", values)
            conn.commit()
            if cur.rowcount == 0:
                _send_json(handler, HTTPStatus.NOT_FOUND, {"error": "User not found"})
                return True
            user = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
    except sqlite3.IntegrityError:
        _send_json(handler, HTTPStatus.CONFLICT, {"error": "A user with this email already exists"})
        return True

    db.log_action(admin["username"], "UPDATE", "user", str(user_id), f"Updated user #{user_id}")
    _send_json(handler, HTTPStatus.OK, {"user": user})
    return True


def _handle_delete_user(handler, user_id: int) -> bool:
    admin = _require_admin(handler)
    if not admin:
        return True

    with db.get_connection() as conn:
        cur = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        if cur.rowcount == 0:
            _send_json(handler, HTTPStatus.NOT_FOUND, {"error": "User not found"})
            return True

    db.log_action(admin["username"], "DELETE", "user", str(user_id), f"Deleted user #{user_id}")
    _send_json(handler, HTTPStatus.OK, {"deleted": user_id})
    return True
