"""API tests for Acme Notes (run: python3 -m unittest discover -s tests)."""
import http.client
import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = server.make_server(0)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        server.STORE.reset()
        self.cookie = None

    def call(self, method, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Content-Type": "application/json"}
        if self.cookie:
            headers["Cookie"] = self.cookie
        conn.request(method, path, json.dumps(body) if body is not None else None, headers)
        resp = conn.getresponse()
        data = json.loads(resp.read() or b"{}")
        if resp.getheader("Set-Cookie"):
            self.cookie = resp.getheader("Set-Cookie").split(";", 1)[0]
        conn.close()
        return resp.status, data

    def login(self, email="olivia@acme.test"):
        status, _ = self.call("POST", "/api/login", {"email": email, "password": "demo"})
        self.assertEqual(status, 200)

    def test_login_needs_the_right_password(self):
        self.assertEqual(self.call("POST", "/api/login", {"email": "olivia@acme.test", "password": "x"})[0], 401)
        self.assertEqual(self.call("GET", "/api/notebooks")[0], 401)
        self.login()
        self.assertEqual(self.call("GET", "/api/me")[1]["name"], "Olivia Owner")

    def test_notebooks_are_per_user(self):
        self.login()
        names = [n["name"] for n in self.call("GET", "/api/notebooks")[1]["notebooks"]]
        self.assertEqual(names, ["Q4 Planning", "Recipes"])
        self.login("mia@acme.test")
        names = [n["name"] for n in self.call("GET", "/api/notebooks")[1]["notebooks"]]
        self.assertEqual(names, ["Travel"])

    def test_create_notebook_and_add_note(self):
        self.login()
        status, body = self.call("POST", "/api/notebooks", {"name": "Ideas"})
        self.assertEqual(status, 201)
        nb = body["notebook"]["id"]
        status, body = self.call("POST", f"/api/notebooks/{nb}/notes", {"title": "First", "text": "Hello"})
        self.assertEqual(status, 201)
        notes = self.call("GET", f"/api/notebooks/{nb}")[1]["notes"]
        self.assertEqual([n["title"] for n in notes], ["First"])

    def test_edit_and_delete_a_note(self):
        self.login()
        nb = self.call("GET", "/api/notebooks")[1]["notebooks"][0]["id"]
        note = self.call("GET", f"/api/notebooks/{nb}")[1]["notes"][0]
        status, body = self.call("PUT", f"/api/notes/{note['id']}", {"text": "Changed"})
        self.assertEqual((status, body["note"]["text"]), (200, "Changed"))
        self.assertEqual(self.call("DELETE", f"/api/notes/{note['id']}")[0], 200)
        self.assertEqual(self.call("PUT", f"/api/notes/{note['id']}", {"text": "x"})[0], 404)

    def test_search_finds_notes(self):
        self.login()
        results = self.call("GET", "/api/search?q=Pancakes")[1]["results"]
        self.assertEqual([r["title"] for r in results], ["Pancakes"])

    def test_pinned_note_comes_first(self):
        self.login()
        nb = self.call("GET", "/api/notebooks")[1]["notebooks"][0]["id"]
        notes = self.call("GET", f"/api/notebooks/{nb}")[1]["notes"]
        last = notes[-1]
        status, body = self.call("PUT", f"/api/notes/{last['id']}", {"pinned": True})
        self.assertEqual((status, body["note"]["pinned"]), (200, True))
        notes = self.call("GET", f"/api/notebooks/{nb}")[1]["notes"]
        self.assertEqual(notes[0]["id"], last["id"])

    def test_pinned_must_be_a_boolean(self):
        self.login()
        nb = self.call("GET", "/api/notebooks")[1]["notebooks"][0]["id"]
        note = self.call("GET", f"/api/notebooks/{nb}")[1]["notes"][0]
        for value in ("false", 1, None):
            status, body = self.call("PUT", f"/api/notes/{note['id']}", {"pinned": value, "title": "changed"})
            self.assertEqual(status, 400, value)
        after = self.call("GET", f"/api/notebooks/{nb}")[1]["notes"][0]
        self.assertEqual((after["title"], after.get("pinned")), (note["title"], note.get("pinned")))

    def test_others_notebooks_are_not_visible(self):
        self.login("otto@acme.test")
        self.assertEqual(self.call("GET", "/api/notebooks/1")[0], 404)


if __name__ == "__main__":
    unittest.main()
