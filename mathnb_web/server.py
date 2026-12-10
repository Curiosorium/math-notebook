"""Local document server. No compute process exists until POST /api/run."""

from __future__ import annotations

import argparse
import fcntl
import hmac
import json
import mimetypes
import os
import secrets
import signal
import subprocess
import sys
import tempfile
import threading
from http.cookies import CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import DEMO_VERSION
from .academy import AcademyService
from .service import MAX_BYTES, Conflict, DocumentService

REPO = Path(__file__).resolve().parents[1]


class WorkbenchServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, service, *, compute=True, token=""):
        self.service = service
        self.academy = AcademyService(service.store.root)
        self.compute = compute
        self.token = token
        self.session_token = secrets.token_urlsafe(32)
        self.run_lock = threading.Lock()
        self.execution_timeout = 30
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    server: WorkbenchServer

    def log_message(self, *_):
        pass  # Do not put project names, credentials or file URLs in logs.

    def reply(self, status, body, content_type="application/json", headers=None):
        if content_type == "application/json":
            body = json.dumps(body, ensure_ascii=False, allow_nan=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; font-src 'self' data:; worker-src 'self' blob:; frame-src 'self' blob:; connect-src 'self' blob:; object-src 'none'; frame-ancestors 'none'",
        )
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        if not self.server.token:
            return True
        from http.cookies import SimpleCookie

        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except CookieError:
            return False
        value = cookie.get("mathnb_session")
        return bool(
            value and hmac.compare_digest(value.value, self.server.session_token)
        )

    def trusted_host(self):
        if self.server.token:
            return True
        host = urlparse("//" + self.headers.get("Host", "")).hostname
        return host in ("127.0.0.1", "localhost", "::1")

    def do_GET(self):
        if not self.trusted_host():
            self.reply(403, {"error": "Untrusted Host"})
            return
        try:
            parsed = urlparse(self.path)
            if parsed.path == "/api/status":
                self.reply(
                    200,
                    {
                        "compute_enabled": self.server.compute,
                        "demo_version": DEMO_VERSION,
                        "authenticated": self.authorized(),
                        "compute_running": self.server.run_lock.locked(),
                    },
                )
                return
            if parsed.path.startswith("/api/") and not self.authorized():
                self.reply(401, {"error": "请先输入访问口令。"})
                return
            if parsed.path == "/api/document":
                self.reply(200, self.server.service.read())
            elif parsed.path == "/api/history":
                self.reply(200, self.server.service.history())
            elif parsed.path == "/api/academy/courses":
                self.reply(200, self.server.academy.list_courses())
            elif parsed.path == "/api/academy/course":
                course_id = parse_qs(parsed.query).get("id", [""])[0]
                self.reply(200, self.server.academy.get_course(course_id))
            elif parsed.path == "/api/backup":
                self.reply(
                    200,
                    self.server.service.archive(),
                    "application/zip",
                    {"Content-Disposition": 'attachment; filename="math-notebook.zip"'},
                )
            elif parsed.path == "/api/asset":
                ref = parse_qs(parsed.query).get("ref", [""])[0]
                path = self.server.service.asset_path(ref)
                mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
                self.reply(200, path.read_bytes(), mime)
            elif parsed.path.startswith("/api/"):
                self.reply(404, {"error": "Not found"})
            else:
                is_demo = parsed.path.startswith("/demo/")
                if is_demo and not self.authorized():
                    self.reply(401, {"error": "请先在工作台登录，再打开 demo。"})
                    return
                static = (REPO / ("demo" if is_demo else "web/dist")).resolve()
                requested = (
                    unquote(
                        parsed.path[len("/demo/") :] if is_demo else parsed.path
                    ).lstrip("/")
                    or "index.html"
                )
                path = (static / requested).resolve()
                if static not in path.parents or not path.is_file():
                    self.reply(
                        404,
                        {
                            "error": "Frontend missing; run npm ci && npm run build in web/"
                        },
                    )
                    return
                self.reply(
                    200,
                    path.read_bytes(),
                    mimetypes.guess_type(path.name)[0] or "application/octet-stream",
                )
        except (ValueError, TypeError, KeyError) as e:
            self.reply(400, {"error": str(e)})
        except FileNotFoundError:
            self.reply(404, {"error": "File not found"})
        except Exception:  # noqa: BLE001 - HTTP boundary must not leak paths or credentials.
            self.reply(500, {"error": "无法读取项目，请检查服务器配置。"})

    def do_POST(self):
        if not self.trusted_host():
            self.reply(403, {"error": "Untrusted Host"})
            return
        try:
            origin = self.headers.get("Origin")
            if origin and urlparse(origin).netloc != self.headers.get("Host"):
                self.reply(403, {"error": "Cross-origin writes are not allowed"})
                return
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > MAX_BYTES:
                self.reply(413, {"error": "Request exceeds 32 MiB limit"})
                return
            content = self.rfile.read(size)
            route = urlparse(self.path).path
            if route == "/api/login":
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("Expected JSON")
                value = json.loads(content).get("token", "")
                if not isinstance(value, str) or not hmac.compare_digest(
                    value, self.server.token
                ):
                    self.reply(401, {"error": "访问口令不正确。"})
                    return
                self.reply(
                    200,
                    {"ok": True},
                    headers={
                        "Set-Cookie": f"mathnb_session={self.server.session_token}; HttpOnly; SameSite=Strict; Path=/"
                    },
                )
                return
            if not self.authorized():
                self.reply(401, {"error": "Authentication required"})
                return
            if route == "/api/academy/import-syllabus-pdf":
                if self.headers.get_content_type() != "application/pdf":
                    raise ValueError("Expected application/pdf")
                course_id = self.headers.get("X-Course-Id", "")
                self.reply(200, self.server.academy.import_syllabus_pdf(course_id, content))
                return
            if route == "/api/upload":
                if self.headers.get_content_type() != "application/octet-stream":
                    raise ValueError("Expected binary upload")
                self.reply(
                    200,
                    self.server.service.upload(
                        unquote(self.headers.get("X-Filename", "")), content
                    ),
                )
                return
            if self.headers.get_content_type() != "application/json":
                raise ValueError("Expected JSON")
            payload = json.loads(content)
            if not isinstance(payload, dict):
                raise TypeError("Expected object")
            if route == "/api/document":
                self.reply(200, self.server.service.save(payload))
            elif route == "/api/restore":
                self.reply(200, self.server.service.restore(payload))
            elif route == "/api/academy/courses":
                self.reply(201, self.server.academy.create_course(payload))
            elif route == "/api/academy/course":
                self.reply(200, self.server.academy.update_course(payload))
            elif route == "/api/academy/archive":
                course_id = payload.get("id", "")
                self.reply(200, self.server.academy.archive_course(course_id))
            elif route == "/api/academy/import-syllabus":
                course_id = payload.get("id", "")
                source_text = payload.get("text", "")
                self.reply(200, self.server.academy.import_syllabus(course_id, source_text))
            elif route == "/api/run":
                self.run_code(payload)
            else:
                self.reply(404, {"error": "Not found"})
        except Conflict as e:
            self.reply(409, {"error": str(e)})
        except (ValueError, TypeError, KeyError) as e:
            self.reply(400, {"error": str(e)})
        except FileNotFoundError:
            self.reply(404, {"error": "File not found"})
        except Exception:  # noqa: BLE001 - HTTP boundary must not leak paths or credentials.
            self.reply(500, {"error": "操作失败，文档未确认为已保存。"})

    def run_code(self, payload):
        if not self.server.compute:
            self.reply(403, {"error": "计算已关闭；文档编辑和保存仍可用。"})
            return
        if not self.server.run_lock.acquire(blocking=False):
            self.reply(409, {"error": "当前已有计算正在运行。"})
            return
        try:
            status, result = self.execute_payload(payload)
        finally:
            self.server.run_lock.release()
        self.reply(status, result)

    def execute_payload(self, payload):
        with (self.server.service.store.mathnb_path / "execution.lock").open(
            "a"
        ) as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return 409, {"error": "另一个会话正在执行计算。"}
            environment = os.environ.copy()
            environment["PYTHONPATH"] = os.pathsep.join(
                [str(REPO / "mathnb"), str(REPO), environment.get("PYTHONPATH", "")]
            )
            with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
                process = subprocess.Popen(
                    [sys.executable, "-m", "mathnb_web.worker"],
                    stdin=subprocess.PIPE,
                    stdout=stdout,
                    stderr=stderr,
                    env=environment,
                    cwd=self.server.service.store.root,
                    start_new_session=True,
                )
                try:
                    process.communicate(
                        json.dumps(payload).encode(),
                        timeout=self.server.execution_timeout,
                    )
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                    return 408, {"error": "计算超时已终止，文档不受影响。"}
                stdout.seek(0)
                result = stdout.read(2 * 1024 * 1024 + 1)
                if len(result) > 2 * 1024 * 1024:
                    return 413, {"error": "计算输出过大。"}
                if process.returncode != 0:
                    return 422, {
                        "error": "Python worker exited unexpectedly. Run scripts/check_compute.py with the demo interpreter to diagnose startup.",
                        "exit_code": process.returncode,
                    }
                return 200, json.loads(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--port", type=int, default=2730)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--no-compute", action="store_true")
    args = parser.parse_args()
    token = os.environ.get("MATHNB_ACCESS_TOKEN", "")
    if args.host not in ("127.0.0.1", "localhost", "::1") and not token:
        parser.error(
            "Non-loopback binding requires MATHNB_ACCESS_TOKEN in the server environment"
        )
    server = WorkbenchServer(
        (args.host, args.port),
        DocumentService(args.project),
        compute=not args.no_compute,
        token=token,
    )
    print(
        f"Math Notebook document server ready on port {server.server_port}; compute {'disabled' if args.no_compute else 'on demand'}",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
