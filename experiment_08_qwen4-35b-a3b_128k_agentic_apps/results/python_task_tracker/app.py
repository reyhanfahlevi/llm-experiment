"""
Task Tracker REST API — SQLite-backed, stdlib-only.

Endpoints:
    GET    /health        -> 200 {"status": "ok"}
    GET    /tasks         -> 200 list of tasks (optional ?done=true|false)
    POST   /tasks         -> 201 create task
    PATCH  /tasks/<id>    -> 200 update task
    DELETE /tasks/<id>    -> 200 delete task
"""

import json
import re
import sqlite3
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# ---------------------------------------------------------------------------
# Database layer
# ---------------------------------------------------------------------------

class TaskStore:
    """Thread-safe SQLite wrapper for task CRUD operations."""

    def __init__(self, db_path: str):
        self._db_path = db_path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._init_schema()

    def _init_schema(self):
        with self._lock:
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    title    TEXT    NOT NULL,
                    done     INTEGER NOT NULL DEFAULT 0,
                    priority TEXT    NOT NULL DEFAULT 'medium'
                )
            """)
            self._conn.commit()

    # -- helpers ------------------------------------------------------------

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "title": row["title"],
            "done": bool(row["done"]),
            "priority": row["priority"],
        }

    # -- CRUD ---------------------------------------------------------------

    def list_tasks(self, done: bool | None = None) -> list[dict]:
        with self._lock:
            if done is None:
                rows = self._conn.execute("SELECT * FROM tasks ORDER BY id").fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM tasks WHERE done = ? ORDER BY id", (int(done),)
                ).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def create_task(self, title: str, priority: str = "medium") -> dict:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO tasks (title, priority) VALUES (?, ?)",
                (title, priority),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return self._row_to_dict(row)

    def update_task(self, task_id: int, **fields) -> dict | None:
        allowed = {"title", "done", "priority"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return self.get_task(task_id)

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [task_id]
        with self._lock:
            self._conn.execute(
                f"UPDATE tasks SET {set_clause} WHERE id = ?", values
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            return self._row_to_dict(row) if row else None

    def get_task(self, task_id: int) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            return self._row_to_dict(row) if row else None

    def delete_task(self, task_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def close(self):
        self._conn.close()


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------

VALID_PRIORITIES = {"low", "medium", "high"}
TASK_ID_RE = re.compile(r"^/tasks/(\d+)$")


class TaskHandler(BaseHTTPRequestHandler):
    """Request handler wired to a TaskStore instance via server.store."""

    # Silence per-request log lines during tests
    def log_message(self, format, *args):
        pass

    # -- response helpers ---------------------------------------------------

    def _send_json(self, status: int, body):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _read_json(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            return json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            return None

    # -- routing ------------------------------------------------------------

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/health":
            self._send_json(200, {"status": "ok"})
            return

        if parsed.path == "/tasks":
            qs = parse_qs(parsed.query)
            done_filter = None
            if "done" in qs:
                val = qs["done"][0].lower()
                if val in ("true", "1"):
                    done_filter = True
                elif val in ("false", "0"):
                    done_filter = False
            tasks = self.server.store.list_tasks(done=done_filter)
            self._send_json(200, tasks)
            return

        self._send_json(404, {"error": "not found"})

    def do_POST(self):
        parsed = urlparse(self.path)

        if parsed.path == "/tasks":
            data = self._read_json()
            if data is None:
                self._send_json(400, {"error": "invalid JSON"})
                return

            title = data.get("title")
            if not isinstance(title, str) or not title.strip():
                self._send_json(400, {"error": "title is required and must be a non-empty string"})
                return

            priority = data.get("priority", "medium")
            if priority not in VALID_PRIORITIES:
                self._send_json(400, {"error": f"priority must be one of {sorted(VALID_PRIORITIES)}"})
                return

            task = self.server.store.create_task(title.strip(), priority)
            self._send_json(201, task)
            return

        self._send_json(404, {"error": "not found"})

    def do_PATCH(self):
        parsed = urlparse(self.path)
        m = TASK_ID_RE.match(parsed.path)
        if not m:
            self._send_json(404, {"error": "not found"})
            return

        task_id = int(m.group(1))
        data = self._read_json()
        if data is None:
            self._send_json(400, {"error": "invalid JSON"})
            return

        # Validate priority if provided
        if "priority" in data and data["priority"] not in VALID_PRIORITIES:
            self._send_json(400, {"error": f"priority must be one of {sorted(VALID_PRIORITIES)}"})
            return

        # Coerce done to int for storage
        fields = dict(data)
        if "done" in fields:
            fields["done"] = int(bool(fields["done"]))

        result = self.server.store.update_task(task_id, **fields)
        if result is None:
            self._send_json(404, {"error": "task not found"})
            return

        self._send_json(200, result)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        m = TASK_ID_RE.match(parsed.path)
        if not m:
            self._send_json(404, {"error": "not found"})
            return

        task_id = int(m.group(1))
        deleted = self.server.store.delete_task(task_id)
        if not deleted:
            self._send_json(404, {"error": "task not found"})
            return

        self._send_json(200, {"deleted": True, "id": task_id})


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------

class _TaskHTTPServer(HTTPServer):
    """Subclass that carries a TaskStore reference."""
    store: TaskStore


def create_server(host: str, port: int, db_path: str) -> _TaskHTTPServer:
    """Create (but don't start) an HTTPServer backed by a TaskStore."""
    store = TaskStore(db_path)
    server = _TaskHTTPServer((host, port), TaskHandler)
    server.store = store
    return server