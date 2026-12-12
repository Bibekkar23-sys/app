"""Unit and integration tests for Graminova AI backend."""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from backend import db
from backend.server import GraminovaHandler


class BackendTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp_dir = tempfile.TemporaryDirectory()
        cls._orig_db_path = db.DB_PATH
        db.DB_PATH = Path(cls._tmp_dir.name) / "test_graminova.db"
        db.init_db()

        handler_cls = partial(GraminovaHandler, directory=str(Path(__file__).resolve().parent.parent))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        db.DB_PATH = cls._orig_db_path
        cls._tmp_dir.cleanup()

    def _request(self, method: str, path: str, body: dict | None = None, token: str = "") -> tuple[int, dict]:
        url = f"http://127.0.0.1:{self.port}{path}"
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_health(self) -> None:
        status, payload = self._request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload.get("status"), "ok")

    def test_student_register_login_and_progress(self) -> None:
        status, reg = self._request(
            "POST",
            "/api/auth/register",
            {"name": "Test Learner", "email": "learner@example.com", "password": "secret123"},
        )
        self.assertEqual(status, 201)
        token = reg["token"]
        self.assertEqual(reg["student"]["email"], "learner@example.com")

        status, enroll = self._request("POST", "/api/student/enroll", {"courseId": "c1", "enrolled": True}, token=token)
        self.assertEqual(status, 200)
        self.assertEqual(enroll["enrolledCourses"], 1)

        status, prog = self._request("POST", "/api/student/progress", {"courseId": "c1", "lessonIndex": 0, "done": True}, token=token)
        self.assertEqual(status, 200)

        status, quiz = self._request("POST", "/api/student/quiz", {"courseId": "c1", "score": 90}, token=token)
        self.assertEqual(status, 200)

        status, state = self._request("GET", "/api/student/state", token=token)
        self.assertEqual(status, 200)
        self.assertIn("c1", state["enrolledIds"])
        self.assertEqual(state["completedLessons"]["c1"], [0])
        self.assertEqual(state["quizScores"]["c1"], 90)


if __name__ == "__main__":
    unittest.main()
