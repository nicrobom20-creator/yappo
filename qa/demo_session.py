"""Authenticate a disposable QA device against the loopback server only."""
from contextlib import closing
from http.client import HTTPConnection
import json
import re
import time
from uuid import uuid4


def demo_token(base: str) -> str:
    match = re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})", base)
    if not match or not 1 <= int(match[1]) <= 65535:
        raise ValueError("Demo QA requires a loopback server on 127.0.0.1")
    port = int(match[1])
    body = json.dumps({"device_id": "qa-" + uuid4().hex}).encode()
    # All journeys share one demo login budget. Wait at most one window
    # (61 seconds including a margin), keeping the same device on each retry.
    for delay in (3, 6, 12, 20, 20, 0):
        # A direct connection never follows redirects or uses an HTTP proxy.
        with closing(HTTPConnection("127.0.0.1", port, timeout=10)) as conn:
            conn.request("POST", "/api/auth/demo", body, {"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status == 200:
                data = json.loads(response.read())
                token = data.get("token") if isinstance(data, dict) else None
                if not isinstance(token, str) or not token.strip():
                    raise ValueError("Loopback /api/auth/demo returned no session token")
                return token
            if response.status != 429 or not delay:
                raise RuntimeError(f"Loopback /api/auth/demo returned HTTP {response.status}")
        print(f"Loopback demo login rate limited. Waiting {delay}s.", flush=True)
        time.sleep(delay)
