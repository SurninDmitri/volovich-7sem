import argparse
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import quote

from common import ROOT, load_env

CDC_DIR = ROOT / "cdc"
CONNECTORS_DIR = CDC_DIR / "connectors"

STAGES = {
    "source": ["01-debezium-postgres.json"],
    "lab4": [
        "01-debezium-postgres.json",
        "02-elasticsearch-tables.json",
        "03-elasticsearch-materials.json",
        "04-redis-students-upsert.json",
        "04b-redis-students-delete.json",
    ],
    "lab5": [
        "05-neo4j-graph.json",
        "06-mongodb-standard-demo.json",
        "07-mongodb-universities.json",
    ],
}
STAGES["all"] = STAGES["lab4"] + STAGES["lab5"]


def substitute(text, env):
    def repl(match):
        key = match.group(1)
        if key not in env:
            raise KeyError(f"Missing required env variable: {key}")
        if text.startswith(("redis://", "mongodb://")) and key in ("REDIS_PASSWORD", "MONGO_USER", "MONGO_PASSWORD"):
            return quote(env[key], safe="")
        return env[key]

    return re.sub(r"\$\{([A-Z0-9_]+)\}", repl, text)


def put_connector(connect_url, name, config):
    url = f"{connect_url.rstrip('/')}/connectors/{name}/config"
    body = json.dumps(config).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="PUT", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return resp.status
    except urllib.error.HTTPError as err:
        raise RuntimeError(f"Failed registering {name}: {err.code} {err.read().decode('utf-8')}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=list(STAGES.keys()))
    parser.add_argument("--files", nargs="+")
    args = parser.parse_args()

    if not args.stage and not args.files:
        parser.error("Specify --stage or --files")

    env = {**load_env(CDC_DIR / ".env"), **os.environ}
    connect_url = env.get("CONNECT_URL", "http://localhost:8083")
    files = args.files if args.files else STAGES[args.stage]

    for fname in files:
        path = CONNECTORS_DIR / fname
        spec = json.loads(path.read_text(encoding="utf-8"))
        for key, value in spec["config"].items():
            spec["config"][key] = substitute(value, env)
        name = spec["name"]
        status = put_connector(connect_url, name, spec["config"])
        print(f"[OK {status}] {name} ({fname})")


if __name__ == "__main__":
    raise SystemExit(main())
