"""Validate a locally built image without publishing it or keeping test credentials."""

import argparse
import http.cookiejar
import json
import os
import re
import secrets
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--image", default="math-notebook:local")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
name = "mathnb-test-" + uuid.uuid4().hex[:12]
volume = name + "-data"
environment = os.environ.copy()
environment["MATHNB_ACCESS_TOKEN"] = secrets.token_urlsafe(32)


def docker(*arguments):
    return subprocess.check_output(
        ["docker", *arguments], env=environment, text=True
    ).strip()


try:
    docker("volume", "create", volume)
    docker(
        "run",
        "--detach",
        "--name",
        name,
        "--publish",
        "127.0.0.1::2730",
        "--env",
        "MATHNB_ACCESS_TOKEN",
        "--mount",
        f"type=volume,source={volume},target=/data",
        args.image,
    )
    address = docker("port", name, "2730/tcp")
    if not re.fullmatch(r"127\.0\.0\.1:\d+", address):
        raise RuntimeError("Unexpected published address")
    base = "http://" + address

    def wait():
        for _ in range(100):
            try:
                with urllib.request.urlopen(
                    base + "/api/status", timeout=1
                ) as response:
                    if response.status == 200:
                        return
            except (OSError, urllib.error.URLError):
                time.sleep(0.2)
        raise RuntimeError("Container failed readiness")

    jar = http.cookiejar.CookieJar()
    client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    def request(path, payload=None):
        req = urllib.request.Request(
            base + "/api/" + path,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={"Content-Type": "application/json"},
        )
        with client.open(req, timeout=40) as response:
            return json.load(response)

    wait()
    try:
        request("document")
        raise AssertionError("Authentication must be required")
    except urllib.error.HTTPError as error:
        assert error.code == 401
    request("login", {"token": environment["MATHNB_ACCESS_TOKEN"]})
    for page in (
        "euler.html",
        "geometry.html",
        "demo.js",
        "geometry-review.js",
        "demo.css",
    ):
        with client.open(base + "/demo/" + page, timeout=5) as response:
            assert response.status == 200
            assert len(response.read()) > 100
    doc = request("document")
    doc["blocks"] = [
        {
            "id": "a" * 32,
            "type": "text",
            "body": "## Container persistence",
            "kind": "",
            "title": "",
            "ref": "",
            "attrs": {},
            "raw_type": "",
            "raw": [],
        }
    ]
    assert request("document", doc)["revision"] == 1
    assert docker("exec", name, "id", "-u") == "10001"
    result = request(
        "run",
        {"blocks": [{"id": "b" * 32, "type": "code", "body": "```python\n6*7\n```"}]},
    )
    assert result["cells"]["b" * 32]["output"] == "42"
    docker("restart", name)
    # Docker may allocate a different ephemeral host port on restart.
    address = docker("port", name, "2730/tcp")
    if not re.fullmatch(r"127\.0\.0\.1:\d+", address):
        raise RuntimeError("Unexpected restarted published address")
    base = "http://" + address
    wait()
    jar.clear()
    request("login", {"token": environment["MATHNB_ACCESS_TOKEN"]})
    restored = request("document")
    assert restored["blocks"][0]["body"] == "## Container persistence"
    assert restored["revision"] == 1
    subprocess.run(
        ["docker", "compose", "config", "--quiet"],
        env=environment,
        cwd=root,
        check=True,
    )
    print(
        "PASS: authentication, non-root uid 10001, computation 42, packaged demo pages, persistent restart, Compose configuration"
    )
finally:
    subprocess.run(
        ["docker", "rm", "--force", name],
        check=False,
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        ["docker", "volume", "rm", volume],
        check=False,
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
