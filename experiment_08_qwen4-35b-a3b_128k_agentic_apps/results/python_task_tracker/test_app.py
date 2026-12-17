"""
Unit tests for the Task Tracker REST API.

Spins up a real HTTP server on a random port in a background thread,
then exercises every endpoint via urllib.
"""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from app import create_server


def _request(method, url, body=None):
    """Send an HTTP request and return (status_code, parsed_json_body)."""
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


class TaskAPITestCase(unittest.TestCase):
    """Integration tests for the Task Tracker API."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls._tmp.close()
        cls.db_path = cls._tmp.name

        cls.server = create_server("127.0.0.1", 0, cls.db_path)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"

        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=5)
        cls.server.server_close()
        cls.server.store.close()
        os.unlink(cls.db_path)

    # -----------------------------------------------------------------------
    # /health
    # -----------------------------------------------------------------------

    def test_health(self):
        status, body = _request("GET", f"{self.base}/health")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ok"})

    # -----------------------------------------------------------------------
    # POST /tasks — creation
    # -----------------------------------------------------------------------

    def test_create_task(self):
        status, body = _request("POST", f"{self.base}/tasks", {
            "title": "Write tests",
            "priority": "high",
        })
        self.assertEqual(status, 201)
        self.assertEqual(body["title"], "Write tests")
        self.assertEqual(body["priority"], "high")
        self.assertFalse(body["done"])
        self.assertIn("id", body)

    def test_create_task_default_priority(self):
        status, body = _request("POST", f"{self.base}/tasks", {
            "title": "Default priority task",
        })
        self.assertEqual(status, 201)
        self.assertEqual(body["priority"], "medium")

    # -----------------------------------------------------------------------
    # POST /tasks — validation (400)
    # -----------------------------------------------------------------------

    def test_create_task_empty_title(self):
        status, body = _request("POST", f"{self.base}/tasks", {"title": ""})
        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_create_task_missing_title(self):
        status, body = _request("POST", f"{self.base}/tasks", {"priority": "low"})
        self.assertEqual(status, 400)

    def test_create_task_invalid_priority(self):
        status, body = _request("POST", f"{self.base}/tasks", {
            "title": "Bad priority",
            "priority": "urgent",
        })
        self.assertEqual(status, 400)

    def test_create_task_invalid_json(self):
        """Send raw bytes that are not valid JSON."""
        req = urllib.request.Request(
            f"{self.base}/tasks",
            data=b"NOT JSON",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as resp:
                self.fail("Expected 400")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 400)

    # -----------------------------------------------------------------------
    # GET /tasks — listing + filtering
    # -----------------------------------------------------------------------

    def test_list_tasks(self):
        # Create a couple of tasks first
        _request("POST", f"{self.base}/tasks", {"title": "Task A"})
        _request("POST", f"{self.base}/tasks", {"title": "Task B", "priority": "low"})

        status, body = _request("GET", f"{self.base}/tasks")
        self.assertEqual(status, 200)
        self.assertIsInstance(body, list)
        self.assertGreaterEqual(len(body), 2)

    def test_filter_done_true(self):
        # Create a task and mark it done
        _, task = _request("POST", f"{self.base}/tasks", {"title": "Done task"})
        _request("PATCH", f"{self.base}/tasks/{task['id']}", {"done": True})

        status, body = _request("GET", f"{self.base}/tasks?done=true")
        self.assertEqual(status, 200)
        self.assertIsInstance(body, list)
        ids = [t["id"] for t in body]
        self.assertIn(task["id"], ids)
        for t in body:
            self.assertTrue(t["done"])

    def test_filter_done_false(self):
        status, body = _request("GET", f"{self.base}/tasks?done=false")
        self.assertEqual(status, 200)
        for t in body:
            self.assertFalse(t["done"])

    # -----------------------------------------------------------------------
    # PATCH /tasks/<id> — update
    # -----------------------------------------------------------------------

    def test_patch_task_title(self):
        _, task = _request("POST", f"{self.base}/tasks", {"title": "Old title"})
        status, body = _request("PATCH", f"{self.base}/tasks/{task['id']}", {
            "title": "New title",
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["title"], "New title")

    def test_patch_task_done(self):
        _, task = _request("POST", f"{self.base}/tasks", {"title": "Toggle"})
        status, body = _request("PATCH", f"{self.base}/tasks/{task['id']}", {
            "done": True,
        })
        self.assertEqual(status, 200)
        self.assertTrue(body["done"])

    def test_patch_task_priority(self):
        _, task = _request("POST", f"{self.base}/tasks", {"title": "Bump"})
        status, body = _request("PATCH", f"{self.base}/tasks/{task['id']}", {
            "priority": "high",
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["priority"], "high")

    def test_patch_task_not_found(self):
        status, body = _request("PATCH", f"{self.base}/tasks/99999", {
            "title": "Ghost",
        })
        self.assertEqual(status, 404)

    # -----------------------------------------------------------------------
    # DELETE /tasks/<id>
    # -----------------------------------------------------------------------

    def test_delete_task(self):
        _, task = _request("POST", f"{self.base}/tasks", {"title": "Delete me"})
        status, body = _request("DELETE", f"{self.base}/tasks/{task['id']}")
        self.assertEqual(status, 200)
        self.assertTrue(body["deleted"])
        self.assertEqual(body["id"], task["id"])

        # Verify it's gone
        status, body = _request("GET", f"{self.base}/tasks")
        ids = [t["id"] for t in body]
        self.assertNotIn(task["id"], ids)

    def test_delete_task_not_found(self):
        status, body = _request("DELETE", f"{self.base}/tasks/99999")
        self.assertEqual(status, 404)

    # -----------------------------------------------------------------------
    # Unknown routes
    # -----------------------------------------------------------------------

    def test_unknown_route(self):
        status, body = _request("GET", f"{self.base}/unknown")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()