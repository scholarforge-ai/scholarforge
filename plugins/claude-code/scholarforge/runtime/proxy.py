#!/usr/bin/env python3
"""ScholarForge MCP front process (standard library only).

MCP clients give a server about 30 s to finish its handshake. The real ScholarForge server needs longer on a
cold start (importing the MCP SDK alone took 36-47 s when the disk cache was cold), and the very first start
installs ScholarForge and its libraries, which takes minutes. This process therefore

* answers ``initialize`` and ``tools/list`` at once from ``manifest.json``, which ``scripts/build_plugins.py``
  recorded from the real server of the same build;
* prepares the runtime in the background (``launcher.ensure_runtime``) and starts the real server, which it
  initializes with the client's own ``initialize`` parameters;
* holds every other request until the server is ready (up to ``SCHOLARFORGE_PROXY_WAIT`` seconds, then a
  tool call is answered with the setup status so the assistant can call again), and afterwards relays every
  message unchanged in both directions.

It speaks the handshake-based protocol versions only: the ``server/discover`` probe of the 2026 protocol is
answered with "method not found", which is how clients recognise a server that needs ``initialize``.

stdout carries the MCP protocol only; diagnostics go to stderr.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import launcher  # noqa: E402  (stdlib-only sibling module)

PROXY_ID = "scholarforge-proxy-"
METHOD_NOT_FOUND = -32601
INTERNAL_ERROR = -32603
HANDSHAKE_TIMEOUT = 600.0
TIDY_DELAY = 30.0  # seconds between the server's start and the tidying: the first tool calls get the disk first


def wait_seconds() -> float:
    try:
        return max(0.0, float(os.environ.get("SCHOLARFORGE_PROXY_WAIT", "100")))
    except ValueError:
        return 100.0


def load_manifest(path: Path | None = None) -> dict:
    return json.loads((path or HERE / "manifest.json").read_text(encoding="utf-8"))


def negotiate(manifest: dict, requested: object) -> str:
    """The protocol version the real server answers for this request (recorded in the manifest)."""
    protocol = manifest["protocol"]
    return protocol["answers"].get(requested, protocol["fallback"]) if isinstance(requested, str) else protocol["fallback"]


def payload(manifest: dict, version: str) -> dict:
    """The recorded ``initialize`` result and tool list for a protocol version (identical ones are aliases)."""
    versions = manifest["versions"]
    entry = versions.get(version, versions[manifest["protocol"]["fallback"]])
    while isinstance(entry, str):
        entry = versions[entry]
    return entry


def _key(request_id: object) -> str:
    return json.dumps(request_id, sort_keys=True)


def start_real_server(status) -> subprocess.Popen:
    """Install or reuse the runtime, then start ``scholarforge.mcp.server`` with pipes for stdin/stdout."""
    previous = launcher.on_log
    launcher.on_log = status
    try:
        py = launcher.ensure_runtime()
    finally:
        launcher.on_log = previous
    status("starting the ScholarForge server")
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW: no console window for the server
    return subprocess.Popen([str(py), "-m", "scholarforge.mcp.server"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, env=env, bufsize=0, creationflags=flags)


class Proxy:
    def __init__(self, manifest: dict, out, start_server=start_real_server, wait: float | None = None, tidy=None):
        self.manifest = manifest
        self.out = out
        self.start_server = start_server
        self.tidy = tidy  # called once, TIDY_DELAY after the first successful start of the server
        self.wait = wait_seconds() if wait is None else wait
        self.lock = threading.RLock()
        self.cv = threading.Condition(self.lock)
        self.out_lock = threading.Lock()
        self.state = "preparing"  # preparing -> ready; failed; stopped (server exited, restarts on demand)
        self.status = "preparing the ScholarForge runtime"
        self.error: str | None = None
        self.client_init: dict | None = None
        self.version = manifest["protocol"]["fallback"]
        self.held: list[tuple[float, bytes, dict | None]] = []
        self.inflight: dict[str, str] = {}
        self.proxy_replies: dict[str, dict] = {}
        self.server: subprocess.Popen | None = None
        self.closing = False
        self.starts = 0
        # requests that bootstrap.ps1 -Relay already answered during the first download (it replays them)
        try:
            self.suppress = {_key(i) for i in json.loads(os.environ.get("SCHOLARFORGE_PROXY_ANSWERED") or "[]")}
        except ValueError:
            self.suppress = set()

    # ------------------------------------------------------------------ output
    def write_client(self, line: bytes) -> None:
        with self.out_lock:
            self.out.write(line + b"\n")
            self.out.flush()

    def _answered_already(self, request_id: object) -> bool:
        key = _key(request_id)
        if key in self.suppress:
            self.suppress.discard(key)
            return True
        return False

    def reply(self, request_id: object, result: dict) -> None:
        if self._answered_already(request_id):
            return
        self.write_client(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}).encode())

    def reply_error(self, request_id: object, code: int, message: str) -> None:
        if self._answered_already(request_id):
            return
        self.write_client(json.dumps({"jsonrpc": "2.0", "id": request_id,
                                      "error": {"code": code, "message": message}}).encode())

    def send_server(self, line: bytes) -> None:
        server = self.server
        if server is None or server.stdin is None:
            return
        try:
            server.stdin.write(line + b"\n")
            server.stdin.flush()
        except OSError:
            pass  # the reader thread notices the exit

    # ------------------------------------------------------------------ status
    def set_status(self, text: str) -> None:
        with self.lock:
            self.status = text.strip()

    def status_text(self) -> str:
        if self.state == "failed":
            return ("ScholarForge could not start on this computer: %s. Check the internet connection and start "
                    "a new session; the setup resumes where it stopped." % (self.error or "unknown error"))
        return ("ScholarForge is still getting ready on this computer (now: %s). The first start downloads and "
                "installs its libraries, which takes a few minutes; later starts take seconds. Nothing has to "
                "be installed by hand: call the tool again in a minute." % self.status)

    def reply_unavailable(self, msg: dict) -> None:
        if msg.get("method") == "tools/call":
            self.reply(msg.get("id"), {"content": [{"type": "text", "text": self.status_text()}], "isError": True})
        else:
            self.reply_error(msg.get("id"), INTERNAL_ERROR, self.status_text())

    # ------------------------------------------------------------------ client side
    def on_client(self, raw: bytes) -> None:
        raw = raw.rstrip(b"\r\n")
        if not raw.strip():
            return
        try:
            msg = json.loads(raw)
        except ValueError:
            msg = None
        if not isinstance(msg, dict):
            with self.lock:
                if self.state == "ready":
                    self.send_server(raw)
            return
        method = msg.get("method")
        is_request = method is not None and "id" in msg
        with self.lock:
            if method == "initialize" and is_request:
                self.client_init = msg.get("params") or {}
                self.version = negotiate(self.manifest, self.client_init.get("protocolVersion"))
                result = dict(payload(self.manifest, self.version)["initialize"])
                result["protocolVersion"] = self.version
                self.reply(msg["id"], result)
                self.cv.notify_all()
                return
            if method == "server/discover" and is_request:
                self.reply_error(msg["id"], METHOD_NOT_FOUND, "Method not found: server/discover")
                return
            if method == "notifications/initialized":
                return  # the proxy initializes the server itself
            if method == "ping" and is_request:
                self.reply(msg["id"], {})
                return
            if self.state == "ready":
                if is_request:
                    self.inflight[_key(msg["id"])] = method
                self.send_server(raw)
                return
            if self.state == "stopped":
                self.launch()  # the server exited after it was ready: start it again for this message
            if method == "tools/list" and is_request:
                self.reply(msg["id"], {"tools": payload(self.manifest, self.version)["tools"]})
                return
            if method == "notifications/cancelled":
                target = _key((msg.get("params") or {}).get("requestId"))
                self.held = [h for h in self.held if not (h[2] and "id" in h[2] and _key(h[2]["id"]) == target)]
                return
            if self.state == "failed":
                if is_request:
                    self.reply_unavailable(msg)
                return
            self.held.append((time.monotonic() + self.wait, raw, msg if is_request else None))

    # ------------------------------------------------------------------ server side
    def launch(self) -> None:
        with self.lock:
            self.state = "preparing"
            self.status = "starting the ScholarForge server"
            self.starts += 1
        threading.Thread(target=self._setup, name="scholarforge-setup", daemon=True).start()

    def _fail(self, error: str) -> None:
        launcher.log("cannot start the ScholarForge server: " + error)
        with self.lock:
            self.state = "failed"
            self.error = error
            for _deadline, _raw, msg in self.held:
                if msg is not None:
                    self.reply_unavailable(msg)
            self.held.clear()
            self.cv.notify_all()

    def _setup(self) -> None:
        try:
            server = self.start_server(self.set_status)
        except BaseException as exc:  # SystemExit from the launcher carries a readable message
            self._fail(str(exc) or type(exc).__name__)
            return
        with self.lock:
            self.server = server
        threading.Thread(target=self._pump, args=(server,), name="scholarforge-server-out", daemon=True).start()
        with self.cv:
            while self.client_init is None and not self.closing:
                self.cv.wait(1.0)
            if self.closing:
                return
            init_id = "%sinit-%d" % (PROXY_ID, self.starts)
            self.send_server(json.dumps({"jsonrpc": "2.0", "id": init_id, "method": "initialize",
                                         "params": self.client_init}).encode())
            deadline = time.monotonic() + HANDSHAKE_TIMEOUT
            while (init_id not in self.proxy_replies and server.poll() is None and not self.closing
                   and time.monotonic() < deadline):
                self.cv.wait(1.0)
            answer = self.proxy_replies.pop(init_id, None)
            if self.closing:
                return
            if answer is None or "error" in answer:
                detail = (answer or {}).get("error", {}).get("message") if answer else None
                if server.poll() is not None:
                    detail = detail or "the server exited with code %s during start-up" % server.returncode
                self._fail(detail or "the server did not answer the handshake")
                return
            agreed = (answer.get("result") or {}).get("protocolVersion")
            if agreed != self.version:
                launcher.log("note: the server chose protocol %s, the client was told %s" % (agreed, self.version))
            self.send_server(b'{"jsonrpc":"2.0","method":"notifications/initialized"}')
            self.state = "ready"
            self.status = "ready"
            for _deadline, raw, msg in self.held:
                if msg is not None:
                    self.inflight[_key(msg["id"])] = msg.get("method", "")
                self.send_server(raw)
            self.held.clear()
            self.cv.notify_all()
            tidy, self.tidy = self.tidy, None
        if tidy is not None:
            timer = threading.Timer(TIDY_DELAY, tidy)
            timer.daemon = True  # never keeps a closed session alive
            timer.start()

    def _pump(self, server: subprocess.Popen) -> None:
        assert server.stdout is not None
        for line in iter(server.stdout.readline, b""):
            line = line.rstrip(b"\r\n")
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                msg = None
            if isinstance(msg, dict) and "method" not in msg and "id" in msg:
                request_id = msg["id"]
                if isinstance(request_id, str) and request_id.startswith(PROXY_ID):
                    with self.cv:
                        self.proxy_replies[request_id] = msg
                        self.cv.notify_all()
                    continue
                with self.lock:
                    self.inflight.pop(_key(request_id), None)
            self.write_client(line)
        code = server.wait()
        with self.cv:
            if self.closing or self.server is not server:
                return
            launcher.log("the ScholarForge server exited with code %s" % code)
            pending = list(self.inflight)
            self.inflight.clear()
            for key in pending:
                self.reply_error(json.loads(key), INTERNAL_ERROR,
                                 "The ScholarForge server stopped (exit code %s); it restarts on the next call." % code)
            if self.state == "ready":
                self.state = "stopped"
            self.server = None
            self.cv.notify_all()

    def _watchdog(self) -> None:
        while not self.closing:
            time.sleep(0.5)
            with self.lock:
                if self.state in ("ready", "failed"):
                    continue
                now = time.monotonic()
                expired = [h for h in self.held if h[2] is not None and h[0] <= now]
                if expired:
                    self.held = [h for h in self.held if h not in expired]
                    for _deadline, _raw, msg in expired:
                        self.reply_unavailable(msg)

    # ------------------------------------------------------------------ main loop
    def run(self, stdin) -> int:
        threading.Thread(target=self._watchdog, name="scholarforge-watchdog", daemon=True).start()
        self.launch()
        for raw in iter(stdin.readline, b""):
            self.on_client(raw)
        self.close()
        return 0

    def close(self) -> None:
        with self.cv:
            self.closing = True
            server = self.server
            self.cv.notify_all()
        if server is not None and server.poll() is None:
            try:
                if server.stdin is not None:
                    server.stdin.close()
                server.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                server.kill()


def main(argv: list[str]) -> int:
    if any(flag in argv for flag in ("--setup", "--reinstall", "--where")):
        return launcher.main(argv)
    try:
        manifest = load_manifest()
    except (OSError, ValueError, KeyError):
        launcher.log("manifest.json is missing: starting the server directly (no instant handshake)")
        return launcher.main(argv)
    return Proxy(manifest, sys.stdout.buffer, tidy=launcher.remove_old_environments).run(sys.stdin.buffer)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
