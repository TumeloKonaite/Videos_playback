"""Assign the single local Garage node to its initial cluster layout."""

import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

admin = "http://garage:3903"
token = os.environ["GARAGE_ADMIN_TOKEN"]
bucket_name = os.environ["S3_BUCKET"]
key_id = os.environ["S3_ACCESS_KEY_ID"]
key_secret = os.environ["S3_SECRET_ACCESS_KEY"]
if not re.fullmatch(r"GK[0-9a-fA-F]{24}", key_id):
    raise ValueError(
        "S3_ACCESS_KEY_ID must be a Garage key ID: 'GK' followed by 24 hexadecimal characters"
    )
if not re.fullmatch(r"[0-9a-fA-F]{64}", key_secret):
    raise ValueError(
        "S3_SECRET_ACCESS_KEY must be 64 hexadecimal characters for a Garage key"
    )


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

# Garage's admin API creates buckets as private by default. Reuse an existing
# bucket/key to make this safe to run on every local startup.
try:
    # Resolve by alias first so a partially completed earlier run is reused.
    bucket = request(f"/v1/bucket?globalAlias={bucket_name}")
except HTTPError as error:
    if error.code != 404:
        raise
    bucket = request("/v1/bucket", "POST", {"globalAlias": bucket_name})
bucket_id = bucket["id"]

keys = request("/v1/key?list")
key = next((item for item in keys if item.get("name") == "beautyvids-development"
            or item.get("accessKeyId") == key_id), None)
if key is None:
    key = request("/v1/key/import", "POST", {
        "name": "beautyvids-development",
        "accessKeyId": key_id,
        "secretAccessKey": key_secret,
    })
elif key.get("accessKeyId") != key_id:
    raise RuntimeError("Existing beautyvids-development key uses a different access key ID; reset Garage data to recreate it")

# Grant only object read/write access on this bucket; owner-level/admin
# permissions are unnecessary for upload URL signing and HEAD verification.
request("/v1/bucket/allow", "POST", {
    "bucketId": bucket_id,
    "accessKeyId": key_id,
    "permissions": {"read": True, "write": True, "owner": False},
})
