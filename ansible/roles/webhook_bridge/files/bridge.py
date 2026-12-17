#!/usr/bin/env python3
"""Host-side Alertmanager webhook bridge with CIDR allowlist, Bearer auth, and direct loopback forwarding."""

import hmac
import http.client
import ipaddress
import json
import os
import socket
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIND_HOST = os.environ.get("WEBHOOK_BIND_HOST", "0.0.0.0")
BIND_PORT = int(os.environ.get("WEBHOOK_BIND_PORT", "8090"))
UPSTREAM_PORT = int(os.environ.get("WEBHOOK_UPSTREAM_PORT", "8091"))
UPSTREAM_PATH = os.environ.get("WEBHOOK_UPSTREAM_PATH", "/webhook/alertmanager")
MAX_BYTES = int(os.environ.get("WEBHOOK_MAX_BYTES", "65536"))
TOKEN_FILE = os.environ.get("WEBHOOK_TOKEN_FILE", "").strip()
IGNORE_ALERTS = {x.strip() for x in os.environ.get("WEBHOOK_IGNORE_ALERTS", "").split(",") if x.strip()}

ALLOW_NETS = [ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128")]
for raw in os.environ.get("WEBHOOK_ALLOW_CIDRS", "").split(","):
    if raw.strip():
        ALLOW_NETS.append(ipaddress.ip_network(raw.strip(), strict=False))

if not TOKEN_FILE:
    sys.exit("webhook-bridge: fatal: WEBHOOK_TOKEN_FILE is required")
try:
    with open(TOKEN_FILE, "r", encoding="utf-8") as fh:
        AUTH_TOKEN = fh.read().strip()
except OSError as exc:
    sys.exit(f"webhook-bridge: fatal: cannot read {TOKEN_FILE}: {exc}")
if len(AUTH_TOKEN) < 16:
    sys.exit(f"webhook-bridge: fatal: token in {TOKEN_FILE} is empty or too short")


def log_event(event, **fields):
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event, **fields}
    sys.stderr.write(json.dumps(rec, ensure_ascii=False) + "\n")
    sys.stderr.flush()


def ip_allowed(addr):
    try:
        ip = ipaddress.ip_address(addr)
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        return any(ip in net for net in ALLOW_NETS)
    except ValueError:
        return False


def forward_to_sandbox(payload_bytes):
    """Direct loopback HTTP/1.1 POST — never follows redirects and ignores HTTP_PROXY."""
    conn = http.client.HTTPConnection("127.0.0.1", UPSTREAM_PORT, timeout=10)
    try:
        conn.request(
            "POST",
            UPSTREAM_PATH,
            body=payload_bytes,
            headers={
                "Host": f"127.0.0.1:{UPSTREAM_PORT}",
                "Content-Type": "application/json",
                "Content-Length": str(len(payload_bytes)),
                "Connection": "close",
            },
        )
        resp = conn.getresponse()
        resp.read(4096)
        return resp.status
    finally:
        conn.close()


class BridgeServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    address_family = socket.AF_INET6 if ":" in BIND_HOST else socket.AF_INET


class BridgeHandler(BaseHTTPRequestHandler):
    server_version = "webhook-bridge/2.0"
    timeout = 10

    def setup(self):
        super().setup()
        self.connection.settimeout(self.timeout)

    def log_message(self, fmt, *args):
        pass

    def _reply(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        ip = self.client_address[0]
        if not ip_allowed(ip):
            log_event("deny-ip", ip=ip, path=self.path)
            return self._reply(403, {"error": "forbidden"})
        if self.path == "/healthz":
            return self._reply(200, {"status": "ok"})
        return self._reply(404, {"error": "not found"})

    def do_POST(self):
        ip = self.client_address[0]
        if not ip_allowed(ip):
            log_event("deny-ip", ip=ip, path=self.path)
            return self._reply(403, {"error": "forbidden"})
        if self.path != "/webhook/alertmanager":
            return self._reply(404, {"error": "not found"})
        if not hmac.compare_digest(self.headers.get("Authorization", ""), f"Bearer {AUTH_TOKEN}"):
            log_event("deny-auth", ip=ip)
            return self._reply(401, {"error": "unauthorized"})

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._reply(400, {"error": "invalid content-length"})
        if length <= 0 or length > MAX_BYTES:
            log_event("deny-size", ip=ip, length=length)
            return self._reply(413 if length > MAX_BYTES else 400, {"error": "invalid body size"})

        try:
            raw = self.rfile.read(length)
        except TimeoutError:
            log_event("deny-timeout", ip=ip)
            return self._reply(408, {"error": "request body timeout"})
        if len(raw) != length:
            return self._reply(400, {"error": "truncated body"})

        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            log_event("deny-json", ip=ip)
            return self._reply(400, {"error": "invalid json"})
        if not isinstance(data, dict) or not isinstance(data.get("alerts"), list):
            return self._reply(400, {"error": "expected alertmanager payload with alerts list"})

        kept, ignored = [], 0
        for alert in data["alerts"]:
            if not isinstance(alert, dict):
                continue
            labels = alert.get("labels") if isinstance(alert.get("labels"), dict) else {}
            if labels.get("alertname", "") in IGNORE_ALERTS:
                ignored += 1
                continue
            kept.append(alert)
        if not kept:
            log_event("alert-ignored", ip=ip, ignored=ignored)
            return self._reply(200, {"status": "ignored", "ignored": ignored})

        names = [
            (a.get("labels") if isinstance(a.get("labels"), dict) else {}).get("alertname", "?")
            for a in kept[:10]
        ]
        payload = json.dumps({**data, "alerts": kept}, ensure_ascii=False).encode("utf-8")
        try:
            status = forward_to_sandbox(payload)
        except (http.client.HTTPException, TimeoutError, OSError) as exc:
            log_event("upstream-unreachable", ip=ip, alerts=names, reason=str(exc)[:200])
            return self._reply(502, {"error": "sandbox webhook listener unreachable"})

        if 200 <= status < 300:
            log_event("alert-forwarded", ip=ip, count=len(kept), alerts=names, upstream_status=status)
            return self._reply(200, {"status": "forwarded", "count": len(kept), "upstream_status": status})
        log_event("upstream-rejected", ip=ip, alerts=names, upstream_status=status)
        return self._reply(502, {"error": "upstream rejected payload", "upstream_status": status})


if __name__ == "__main__":
    log_event(
        "bridge-start",
        bind=f"{BIND_HOST}:{BIND_PORT}",
        upstream=f"http://127.0.0.1:{UPSTREAM_PORT}{UPSTREAM_PATH}",
        cidrs=len(ALLOW_NETS),
    )
    BridgeServer((BIND_HOST, BIND_PORT), BridgeHandler).serve_forever()
