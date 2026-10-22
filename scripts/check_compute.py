"""Fail before serving demos if actual marimo computation cannot start."""

import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
environment = os.environ.copy()
environment["PYTHONPATH"] = os.pathsep.join(
    [str(root / "mathnb"), str(root), environment.get("PYTHONPATH", "")]
)
print(
    f"Python {platform.python_version()} on {platform.system()}; interpreter: {sys.executable}",
    flush=True,
)
payload = {
    "blocks": [
        {
            "id": "f" * 32,
            "type": "code",
            "body": "sum(n for n in range(1000) if n % 3 == 0 or n % 5 == 0)",
        }
    ]
}
try:
    with tempfile.TemporaryDirectory(prefix="mathnb-compute-check-") as directory:
        result = subprocess.run(
            [sys.executable, "-m", "mathnb_web.worker"],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            cwd=directory,
            env=environment,
            timeout=30,
            check=False,
        )
    if result.returncode:
        raise RuntimeError(
            f"Worker exited with code {result.returncode}.\n{result.stderr[-4000:]}"
        )
    data = json.loads(result.stdout)
    if not data["succeeded"]:
        raise RuntimeError(
            "\n".join(cell["error"] or "" for cell in data["cells"].values())
        )
    if data["cells"]["f" * 32]["output"] != "233168":
        raise RuntimeError("Unexpected result from the Euler startup check")
except (RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
    print(f"Compute startup check FAILED:\n{error}", file=sys.stderr)
    print(
        "The demo server was not started. Copy this diagnostic when reporting the problem.",
        file=sys.stderr,
    )
    raise SystemExit(1) from None
print(
    "PASS: real marimo execution returned 233168 · English demos en-2026-10-23.2",
    flush=True,
)
