import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_env(path):
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip("'\"")
    return env


def wait_until(predicate, timeout=30, interval=0.5, label="condition"):
    deadline = time.time() + timeout
    last_val = None
    while time.time() < deadline:
        last_val = predicate()
        if last_val:
            return last_val
        time.sleep(interval)
    raise AssertionError(f"Timeout waiting for {label} (last={last_val!r})")


def gateway_token(gw_url, gw_env):
    req = urllib.request.Request(
        f"{gw_url}/token",
        data=urllib.parse.urlencode(
            {"username": gw_env["AUTH_USERNAME"], "password": gw_env["AUTH_PASSWORD"]}
        ).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    return json.loads(urllib.request.urlopen(req, timeout=10).read())["access_token"]


def gateway_get(gw_url, token, path, params):
    url = f"{gw_url}{path}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


def reports(gw_url, token):
    return {
        "lab01": gateway_get(
            gw_url,
            token,
            "/reports/attendance",
            {"term": "целостность", "date_from": "2026-09-07", "date_to": "2026-10-29"},
        ),
        "lab02": gateway_get(gw_url, token, "/reports/classrooms", {"course_id": 17, "academic_year": 2026, "semester": 5}),
        "lab03": gateway_get(gw_url, token, "/reports/hours", {"group_code": "БСБО-16-23"}),
    }
