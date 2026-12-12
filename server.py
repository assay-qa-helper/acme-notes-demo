#!/usr/bin/env python3
"""Acme Notes: a small notes app used to try Assay (demo data, kept in memory).

    python3 server.py            # http://127.0.0.1:8765
    python3 server.py --port 9000

Users (password "demo" for all): olivia@acme.test (owner of most notebooks), eddie@acme.test, mia@acme.test,
otto@acme.test. POST /api/reset puts the demo data back.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import secrets
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

STATIC = Path(__file__).resolve().parent / "static"
USERS = {"olivia@acme.test": "Olivia Owner", "eddie@acme.test": "Eddie Editor", "mia@acme.test": "Mia Member",
         "otto@acme.test": "Otto Outsider"}
PASSWORD = "demo"
TITLE_LIMIT = 100


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.sessions: dict[str, str] = {}
            self.seq = 0
            self.notebooks: dict[int, dict] = {}
            self.notes: dict[int, dict] = {}
            self.shares: dict[int, list[dict]] = {}
            for owner, name, notes in (
                ("olivia@acme.test", "Q4 Planning", [("Roadmap", "Ship sharing in November."),
                                                     ("Budget", "Ask finance for the Q4 numbers.")]),
                ("olivia@acme.test", "Recipes", [("Pancakes", "Flour, milk, two eggs."),
                                                 ("Lemon cake", "Bake 40 minutes at 180°C.")]),
                ("mia@acme.test", "Travel", [("Packing list", "Passport, charger, adapter.")]),
            ):
                nb = self._add_notebook(owner, name)
                for title, text in notes:
                    self._add_note(nb["id"], title, text)

    def _id(self) -> int:
        self.seq += 1
        return self.seq

    def _add_notebook(self, owner, name):
        nb = {"id": self._id(), "owner": owner, "name": name, "created_at": now()}
        self.notebooks[nb["id"]] = nb
        return nb

    def _add_note(self, notebook_id, title, text):
        ts = now()
        note = {"id": self._id(), "notebook_id": notebook_id, "title": title, "text": text, "created_at": ts,
                "updated_at": ts}
        self.notes[note["id"]] = note
        return note


STORE = Store()


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


SHARE_ROLES = ("reader",)


def notebook_view(nb: dict, user: str | None = None) -> dict:
    notes = [n for n in STORE.notes.values() if n["notebook_id"] == nb["id"]]
    shares = STORE.shares.get(nb["id"], [])
    role = "owner" if user == nb["owner"] else next((s["role"] for s in shares if s["email"] == user), None)
    return {**nb, "owner_name": USERS.get(nb["owner"], nb["owner"]), "note_count": len(notes),
            "shared_with": len(shares), "role": role}


def visible_notebooks(user: str) -> list[dict]:
    return [nb for nb in STORE.notebooks.values()
            if nb["owner"] == user or any(s["email"] == user for s in STORE.shares.get(nb["id"], []))]


def notebook_for(user: str, nb_id: int) -> dict:
    nb = STORE.notebooks.get(nb_id)
    if not nb or nb not in visible_notebooks(user):
        raise ApiError(404, "notebook not found")
    return nb


class Handler(BaseHTTPRequestHandler):
    server_version = "AcmeNotes/1.0"

    def log_message(self, fmt, *args):
        pass

    # ---- plumbing ----
    def _send(self, status: int, body: bytes, ctype: str, headers: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, obj, headers=None):
        self._send(status, json.dumps(obj).encode(), "application/json", headers)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            data = json.loads(self.rfile.read(n))
        except ValueError:
            raise ApiError(400, "invalid JSON")
        if not isinstance(data, dict):
            raise ApiError(400, "expected a JSON object")
        return data

    def _user(self) -> str:
        m = re.search(r"(?:^|;\s*)sid=([A-Za-z0-9_-]+)", self.headers.get("Cookie") or "")
        user = STORE.sessions.get(m.group(1)) if m else None
        if not user:
            raise ApiError(401, "please log in")
        return user

    def _static(self, path: str):
        name = "index.html" if path in ("/", "") else path.lstrip("/")
        f = (STATIC / name).resolve()
        if STATIC not in f.parents or not f.is_file():
            return self._send(404, b"not found", "text/plain")
        ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css"}.get(
            f.suffix, "application/octet-stream")
        self._send(200, f.read_bytes(), ctype)

    def _route(self, method: str):
        url = urlparse(self.path)
        path = url.path
        if not path.startswith("/api/"):
            if method != "GET":
                raise ApiError(404, "not found")
            return self._static(path)
        if method == "POST" and path == "/api/reset":
            STORE.reset()
            return self._json(200, {"ok": True})
        with STORE.lock:
            return self._api(method, path, parse_qs(url.query))

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")

    def _handle(self, method):
        try:
            self._route(method)
        except ApiError as exc:
            self._json(exc.status, {"error": exc.message})
        except Exception:
            self._json(500, {"error": "Internal error"})

    # ---- the API ----
    def _api(self, method, path, query):
        if method == "POST" and path == "/api/login":
            b = self._body()
            email = str(b.get("email") or "").strip().lower()
            if email not in USERS or b.get("password") != PASSWORD:
                raise ApiError(401, "wrong email or password")
            sid = secrets.token_urlsafe(24)
            STORE.sessions[sid] = email
            return self._json(200, {"email": email, "name": USERS[email]},
                              {"Set-Cookie": f"sid={sid}; Path=/; HttpOnly; SameSite=Lax"})
        if method == "POST" and path == "/api/logout":
            self._user()
            return self._json(200, {"ok": True})

        user = self._user()
        if method == "GET" and path == "/api/me":
            return self._json(200, {"email": user, "name": USERS[user]})
        if method == "GET" and path == "/api/notebooks":
            return self._json(200, {"notebooks": [notebook_view(nb, user) for nb in sorted(
                visible_notebooks(user), key=lambda n: n["name"].lower())]})
        if method == "POST" and path == "/api/notebooks":
            name = str(self._body().get("name") or "")
            nb = STORE._add_notebook(user, html.escape(name.strip()))
            return self._json(201, {"notebook": notebook_view(nb)})
        if method == "GET" and path == "/api/search":
            q = (query.get("q") or [""])[0].strip()
            if not q:
                return self._json(200, {"results": []})
            mine = {nb["id"]: nb for nb in visible_notebooks(user)}
            hits = [n for n in STORE.notes.values() if n["notebook_id"] in mine
                    and (q in n["title"] or q in n["text"])]
            return self._json(200, {"results": [{**n, "notebook": mine[n["notebook_id"]]["name"]} for n in hits]})

        m = re.fullmatch(r"/api/notebooks/(\d+)", path)
        if m:
            nb = notebook_for(user, int(m.group(1)))
            if method == "GET":
                notes = sorted((n for n in STORE.notes.values() if n["notebook_id"] == nb["id"]),
                               key=lambda n: n["id"])
                members = [{**s, "name": USERS.get(s["email"], s["email"])} for s in STORE.shares.get(nb["id"], [])]
                return self._json(200, {"notebook": notebook_view(nb, user), "notes": notes, "members": members})
            if method == "DELETE":
                for nid in [n["id"] for n in STORE.notes.values() if n["notebook_id"] == nb["id"]]:
                    del STORE.notes[nid]
                del STORE.notebooks[nb["id"]]
                return self._json(200, {"ok": True})
        m = re.fullmatch(r"/api/notebooks/(\d+)/share", path)
        if m and method == "POST":
            nb = notebook_for(user, int(m.group(1)))
            b = self._body()
            email = str(b.get("email") or "").strip().lower()
            role = str(b.get("role") or "reader")
            if email not in USERS:
                raise ApiError(400, "no Acme Notes user has this email")
            if email == nb["owner"]:
                raise ApiError(400, "you already own this notebook")
            if role not in SHARE_ROLES:
                raise ApiError(400, f"unknown role {role}")
            STORE.shares.setdefault(nb["id"], []).append({"email": email, "role": role, "shared_at": now()})
            return self._json(201, {"notebook": notebook_view(nb, user)})
        m = re.fullmatch(r"/api/notebooks/(\d+)/notes", path)
        if m and method == "POST":
            nb = notebook_for(user, int(m.group(1)))
            b = self._body()
            title = str(b.get("title") or "").strip()
            if not title:
                raise ApiError(400, "a note needs a title")
            note = STORE._add_note(nb["id"], title[:TITLE_LIMIT] if len(title) <= TITLE_LIMIT else None,
                                   str(b.get("text") or ""))
            note["title"].strip()
            return self._json(201, {"note": note})
        m = re.fullmatch(r"/api/notes/(\d+)", path)
        if m:
            note = STORE.notes.get(int(m.group(1)))
            if not note:
                raise ApiError(404, "note not found")
            notebook_for(user, note["notebook_id"])
            if method == "PUT":
                b = self._body()
                if "title" in b:
                    if not str(b["title"]).strip():
                        raise ApiError(400, "a note needs a title")
                    note["title"] = str(b["title"]).strip()
                if "text" in b:
                    note["text"] = str(b["text"])
                return self._json(200, {"note": note})
            if method == "DELETE":
                del STORE.notes[note["id"]]
                return self._json(200, {"ok": True})
        raise ApiError(404, "not found")


def make_server(port: int = 8765, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main():
    ap = argparse.ArgumentParser(description="Acme Notes demo app")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    srv = make_server(args.port)
    print(f"Acme Notes on http://127.0.0.1:{args.port}  (log in as olivia@acme.test / demo)", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
