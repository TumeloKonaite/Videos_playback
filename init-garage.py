"""Assign the single local Garage node to its initial cluster layout."""

import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

admin = "http://garage:3903"
token = os.environ["GARAGE_ADMIN_TOKEN"]


def request(path, method="GET", body=None):
    headers = {"Authorization": f"Bearer {token}"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = Request(f"{admin}{path}", data=data, headers=headers, method=method)
    with urlopen(req, timeout=3) as response:
        raw = response.read()
    return json.loads(raw) if raw else None


for attempt in range(60):
    try:
        status = request("/v1/status")
        break
    except (HTTPError, URLError, TimeoutError, OSError):
        if attempt == 59:
            raise
        time.sleep(1)

layout = request("/v1/layout")
if layout.get("version", 0) == 0:
    node_id = status["node"]
    request("/v1/layout", "POST", [{
        "id": node_id,
        "zone": "dc1",
        "capacity": 1073741824,
        "tags": [],
    }])
    layout = request("/v1/layout")
    request("/v1/layout/apply", "POST", {"version": layout["version"] + 1})
