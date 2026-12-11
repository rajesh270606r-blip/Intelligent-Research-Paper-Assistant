"""Tiny client so the evaluation scripts test the running app (standard library only)."""
import getpass
import json
import os
import urllib.error
import urllib.request

BASE = os.environ.get("RA_API_URL", "http://127.0.0.1:8000/api/v1")


class Client:
    def __init__(self):
        if not BASE.startswith(("http://127.0.0.1", "http://localhost", "https://")):
            raise SystemExit("RA_API_URL must be local or use https.")
        email = os.environ.get("RA_EMAIL") or input("App email: ")
        password = os.environ.get("RA_PASSWORD") or getpass.getpass("App password: ")
        self.token = ""
        self.token = self.call("/auth/login", {"email": email.strip(), "password": password})["token"]

    def call(self, path: str, body: dict | None = None):
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(BASE + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"API error {exc.code}: {exc.read().decode(errors='replace')}")
        except urllib.error.URLError as exc:
            raise SystemExit(f"Cannot reach the backend at {BASE}: {exc.reason}")
