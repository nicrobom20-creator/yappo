"""Small loopback-only read benchmark. Use a disposable demo database."""
from concurrent.futures import ThreadPoolExecutor
from json import dumps, loads
from statistics import median, quantiles
from time import perf_counter
from urllib.request import Request, urlopen
from uuid import uuid4

BASE = "http://127.0.0.1:3033"


def call(path, body=None, token=""):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = dumps(body).encode() if body else None
    with urlopen(Request(BASE + path, data=data, headers=headers), timeout=10) as response:
        return loads(response.read())


def benchmark():
    token = call("/api/auth/demo", {"device_id": "qa-" + uuid4().hex})["token"]
    call("/api/onboarding", dict(language="zh", mascot="parrot", daily_goal=10, timezone="UTC",
                                 age_band="teen", consent_terms=True, consent_voice=False), token)

    def visit(_):
        start = perf_counter()
        assert call("/api/path", token=token)["chapters"]
        return (perf_counter() - start) * 1000

    visit(0)
    with ThreadPoolExecutor(max_workers=4) as pool:
        durations = list(pool.map(visit, range(40)))
    print(f"GET /api/path   n=40 workers=4 median={median(durations):.1f} ms "
          f"p95={quantiles(durations, n=20, method='inclusive')[18]:.1f} ms")


if __name__ == "__main__":
    benchmark()
