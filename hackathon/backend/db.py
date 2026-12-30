"""SQLite database layer for Graminova AI Admin Backend."""

import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "graminova_admin.db"
SESSION_TTL_HOURS = 12


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def hash_password(password: str, salt: bytes | None = None) -> str:
    if salt is None:
        salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}:{dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, dk_hex = stored_hash.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return hmac.compare_digest(actual, expected)


def init_db() -> None:
    """Initialize tables and seed default admin if none exists."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'superadmin',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                admin_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                level TEXT NOT NULL DEFAULT 'Beginner',
                duration TEXT NOT NULL DEFAULT '4 weeks',
                instructor TEXT NOT NULL DEFAULT 'Graminova Faculty',
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'published',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                role TEXT NOT NULL DEFAULT 'student',
                status TEXT NOT NULL DEFAULT 'active',
                enrolled_courses INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                password_hash TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '',
                location TEXT NOT NULL DEFAULT '',
                school TEXT NOT NULL DEFAULT '',
                language TEXT NOT NULL DEFAULT 'English',
                bio TEXT NOT NULL DEFAULT '',
                study_hours INTEGER NOT NULL DEFAULT 0,
                base_quiz_avg INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS student_sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS enrollments (
                user_id INTEGER NOT NULL,
                course_id TEXT NOT NULL,
                enrolled_at TEXT NOT NULL,
                PRIMARY KEY (user_id, course_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS lesson_progress (
                user_id INTEGER NOT NULL,
                course_id TEXT NOT NULL,
                lesson_index INTEGER NOT NULL,
                completed_at TEXT NOT NULL,
                PRIMARY KEY (user_id, course_id, lesson_index),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS quiz_scores (
                user_id INTEGER NOT NULL,
                course_id TEXT NOT NULL,
                score INTEGER NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, course_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id INTEGER PRIMARY KEY,
                offline_packs_json TEXT NOT NULL DEFAULT '[]',
                low_data_mode INTEGER NOT NULL DEFAULT 0,
                whatsapp_lite INTEGER NOT NULL DEFAULT 0,
                skill_gap_json TEXT NOT NULL DEFAULT 'null',
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS otp_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                channel TEXT NOT NULL,
                target TEXT NOT NULL,
                code TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_username TEXT NOT NULL,
                action TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL DEFAULT '',
                details TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )

        # Migrate existing users table if created before student columns existed
        existing_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        migrations = {
            "student_id": "TEXT NOT NULL DEFAULT ''",
            "password_hash": "TEXT NOT NULL DEFAULT ''",
            "phone": "TEXT NOT NULL DEFAULT ''",
            "location": "TEXT NOT NULL DEFAULT ''",
            "school": "TEXT NOT NULL DEFAULT ''",
            "language": "TEXT NOT NULL DEFAULT 'English'",
            "bio": "TEXT NOT NULL DEFAULT ''",
            "study_hours": "INTEGER NOT NULL DEFAULT 0",
            "base_quiz_avg": "INTEGER NOT NULL DEFAULT 0",
            "email_verified": "INTEGER NOT NULL DEFAULT 0",
            "phone_verified": "INTEGER NOT NULL DEFAULT 0",
        }
        for col, col_def in migrations.items():
            if col not in existing_cols:
                conn.execute(f"ALTER TABLE users ADD COLUMN {col} {col_def}")

        existing = conn.execute("SELECT COUNT(*) AS cnt FROM admins").fetchone()["cnt"]
        if existing == 0:
            now = _utc_now_iso()
            conn.execute(
                "INSERT INTO admins (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                ("admin", hash_password("admin@123"), "superadmin", now),
            )

        existing_users = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        if existing_users == 0:
            now = _utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO users (
                    name, email, student_id, role, status, enrolled_courses, created_at,
                    password_hash, phone, location, school, language, bio, study_hours, base_quiz_avg
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "Aarav Mondal",
                    "aarav.mondal@example.com",
                    "STU-2026-01",
                    "student",
                    "active",
                    2,
                    now,
                    hash_password("Student@2026"),
                    "+91 98765 43210",
                    "Bankura, West Bengal / Odisha Cluster",
                    "Rural Higher Secondary & ITI Partner Center",
                    "Odia / Bengali",
                    "First-generation rural learner building job-ready digital, electrical safety, and Python skills through 5-7 min offline micro-lessons and a verified Skill Passport.",
                    28,
                    84,
                ),
            )
            demo_id = cur.lastrowid
            conn.execute(
                "INSERT INTO enrollments (user_id, course_id, enrolled_at) VALUES (?, ?, ?)",
                (demo_id, "c1", now),
            )
            conn.execute(
                "INSERT INTO enrollments (user_id, course_id, enrolled_at) VALUES (?, ?, ?)",
                (demo_id, "c4", now),
            )
            conn.execute(
                "INSERT INTO quiz_scores (user_id, course_id, score, updated_at) VALUES (?, ?, ?, ?)",
                (demo_id, "c1", 85, now),
            )
            conn.execute(
                "INSERT INTO quiz_scores (user_id, course_id, score, updated_at) VALUES (?, ?, ?, ?)",
                (demo_id, "c4", 92, now),
            )
            conn.execute(
                "INSERT INTO user_preferences (user_id, offline_packs_json, low_data_mode, whatsapp_lite) VALUES (?, ?, 0, 0)",
                (demo_id, '["c1", "c7"]'),
            )
        conn.commit()


def create_session(admin_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=SESSION_TTL_HOURS)
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO sessions (token, admin_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (token, admin_id, expires.isoformat(), now.isoformat()),
        )
        conn.commit()
    return token


def get_session_admin(token: str) -> dict | None:
    if not token:
        return None
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT a.id, a.username, a.role, s.expires_at
            FROM sessions s
            JOIN admins a ON a.id = s.admin_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        if not row:
            return None
        expires_at = datetime.fromisoformat(row["expires_at"])
        if expires_at < datetime.now(timezone.utc):
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()
            return None
        return {"id": row["id"], "username": row["username"], "role": row["role"]}


def delete_session(token: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()


def log_action(
    admin_username: str,
    action: str,
    target_type: str,
    target_id: str = "",
    details: str = "",
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (admin_username, action, target_type, target_id, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (admin_username, action, target_type, str(target_id), details, _utc_now_iso()),
        )
        conn.commit()


def create_student_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=SESSION_TTL_HOURS)
    with get_connection() as conn:
        conn.execute("DELETE FROM student_sessions WHERE user_id = ?", (user_id,))
        conn.execute(
            "INSERT INTO student_sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (token, user_id, expires.isoformat(), now.isoformat()),
        )
        conn.commit()
    return token


def get_session_student(token: str) -> dict | None:
    if not token:
        return None
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.student_id, u.name, u.email, u.role, u.status, u.phone, u.location,
                   u.school, u.language, u.bio, u.study_hours, u.base_quiz_avg,
                   u.email_verified, u.phone_verified,
                   u.created_at, s.expires_at
            FROM student_sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        if not row:
            return None
        expires_at = datetime.fromisoformat(row["expires_at"])
        if expires_at < datetime.now(timezone.utc):
            conn.execute("DELETE FROM student_sessions WHERE token = ?", (token,))
            conn.commit()
            return None
        return {
            "id": row["id"],
            "studentId": row["student_id"] or f"STU-2026-{row['id']:02d}",
            "name": row["name"],
            "email": row["email"],
            "role": row["role"],
            "status": row["status"],
            "phone": row["phone"],
            "location": row["location"],
            "school": row["school"],
            "language": row["language"],
            "bio": row["bio"],
            "studyHours": row["study_hours"],
            "baseQuizAvg": row["base_quiz_avg"],
            "emailVerified": bool(row["email_verified"]),
            "phoneVerified": bool(row["phone_verified"]),
            "joined": row["created_at"][:10],
        }


def delete_student_session(token: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM student_sessions WHERE token = ?", (token,))
        conn.commit()


def generate_student_id(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT COALESCE(MAX(id), 0) AS max_id FROM users").fetchone()
    next_num = (row["max_id"] if row else 0) + 1
    return f"STU-2026-{next_num:02d}"


def get_student_state(user_id: int) -> dict:
    with get_connection() as conn:
        enrolled_rows = conn.execute(
            "SELECT course_id FROM enrollments WHERE user_id = ? ORDER BY enrolled_at ASC",
            (user_id,),
        ).fetchall()
        enrolled_ids = [r["course_id"] for r in enrolled_rows]

        progress_rows = conn.execute(
            "SELECT course_id, lesson_index FROM lesson_progress WHERE user_id = ? ORDER BY lesson_index ASC",
            (user_id,),
        ).fetchall()
        completed_lessons: dict[str, list[int]] = {}
        for r in progress_rows:
            completed_lessons.setdefault(r["course_id"], []).append(r["lesson_index"])

        quiz_rows = conn.execute(
            "SELECT course_id, score FROM quiz_scores WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        quiz_scores = {r["course_id"]: r["score"] for r in quiz_rows}

        pref_row = conn.execute(
            "SELECT offline_packs_json, low_data_mode, whatsapp_lite, skill_gap_json FROM user_preferences WHERE user_id = ?",
            (user_id,),
        ).fetchone()

    return {
        "enrolledIds": enrolled_ids,
        "completedLessons": completed_lessons,
        "quizScores": quiz_scores,
        "offlinePacksJson": pref_row["offline_packs_json"] if pref_row else "[]",
        "lowDataMode": bool(pref_row["low_data_mode"]) if pref_row else False,
        "whatsappLite": bool(pref_row["whatsapp_lite"]) if pref_row else False,
        "skillGapJson": pref_row["skill_gap_json"] if pref_row else "null",
    }
