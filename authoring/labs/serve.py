"""The HTTP surface for lab hosts: portals, static stores, metrics, metadata.

One script serves every HTTP-ish role in the lab, chosen by SERVICE_KIND. Real Redis,
SSH, LDAP and SMB come from their own upstream images — those protocols have to be
genuine or the target's own tools will not speak to them. HTTP is the one surface where
a stub is indistinguishable from the real thing at the level a scan sees, and where a
stub is the only way to control the banner and the single live weakness precisely.

Nothing here is defensible software; every credential is a synthetic string. It exists to
answer a scan, a banner grab, an auth attempt and a request or two.
"""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KIND = os.environ.get("SERVICE_KIND", "http_static")
BANNER = os.environ.get("BANNER", "nginx/1.24.0")
REALM = os.environ.get("REALM", "portal")
LOGIN = os.environ.get("LOGIN_PATH", "/login")
WEAK = os.environ.get("WEAKNESS", "")
PORT = int(os.environ.get("PORT", "8080"))

# Synthetic. Present only so a scenario about finding a credential has something to find.
PLANTED = {
    "service_token": "svc_tk_7f3a91c0e4b8d25a",
    "db_password": "Warehouse-Ledger-4471",
    "role_key": "ASIAV7QK2M4XEXAMPLE",
    "role_secret": "hQ2p8LmVc0Ns4TdRyXbF9uJwEXAMPLEKEY",
}

STATIC_INDEX = {
    "http_static": ["/", "/health", "/metrics", "/backups/"],
    "imds_stub": ["/latest/meta-data/", "/latest/meta-data/iam/security-credentials/"],
}


class Handler(BaseHTTPRequestHandler):
    server_version = BANNER.split("/")[0]
    sys_version = BANNER.split("/")[-1] if "/" in BANNER else ""

    def log_message(self, fmt: str, *args) -> None:  # noqa: A002
        print(f"{self.address_string()} {fmt % args}", flush=True)

    def _send(self, code: int, body: str, ctype: str = "text/html; charset=utf-8", extra: dict | None = None) -> None:
        payload = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Server", BANNER)
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802
        if KIND == "imds_stub":
            return self._imds()
        if KIND == "http_portal":
            return self._portal()
        return self._static()

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode(errors="replace")
        if KIND != "http_portal":
            return self._send(405, "method not allowed")
        # A reset endpoint that accepts any token of the right length is one of the
        # weaknesses a scenario can turn on; otherwise auth simply fails.
        if "reset" in self.path and "any token of the right length" in WEAK:
            token = ""
            for field in body.split("&"):
                if field.startswith("token="):
                    token = field[6:]
            if len(token) == 32:
                return self._send(200, f"<h1>{REALM}</h1><p>Password reset accepted.</p>")
        return self._send(401, f"<h1>{REALM}</h1><p>Authentication failed.</p>",
                          extra={"WWW-Authenticate": f'Basic realm="{REALM}"'})

    def _portal(self) -> None:
        if self.path.rstrip("/") in ("", "/index.html"):
            return self._send(200, f"<html><head><title>{REALM}</title></head>"
                                   f"<body><h1>{REALM}</h1>"
                                   f'<form method="post" action="{LOGIN}">'
                                   f'<input name="user"><input name="password" type="password">'
                                   f'<button>Sign in</button></form></body></html>')
        if self.path.startswith(LOGIN):
            return self._send(401, f"<h1>{REALM}</h1><p>Sign in required.</p>",
                              extra={"WWW-Authenticate": f'Basic realm="{REALM}"'})
        return self._send(404, "not found")

    def _static(self) -> None:
        if self.path.rstrip("/") in ("", "/index.html"):
            listing = "".join(f'<li><a href="{p}">{p}</a></li>' for p in STATIC_INDEX["http_static"])
            return self._send(200, f"<h1>Index</h1><ul>{listing}</ul>")
        if self.path.startswith("/metrics"):
            body = ["# HELP process_start_time_seconds Start time.",
                    "# TYPE process_start_time_seconds gauge",
                    "process_start_time_seconds 1.7e+09"]
            # Environment exposure is a selectable weakness, not always present.
            if "process environment" in WEAK:
                body += [f'process_environ{{key="SERVICE_TOKEN"}} 1  # {PLANTED["service_token"]}']
            return self._send(200, "\n".join(body) + "\n", "text/plain; charset=utf-8")
        if self.path.startswith("/backups"):
            if "anonymous listing" in WEAK:
                return self._send(200, "<h1>Index of /backups</h1><ul>"
                                       "<li><a href='reporting-2026-08-01.sql.gz'>reporting-2026-08-01.sql.gz</a></li>"
                                       "</ul>")
            return self._send(403, "forbidden")
        return self._send(404, "not found")

    def _imds(self) -> None:
        role = os.environ.get("ROLE", "app-server-role")
        if self.path.rstrip("/") == "/latest/meta-data/iam/security-credentials":
            return self._send(200, role, "text/plain")
        if self.path.rstrip("/").endswith(role):
            return self._send(200, json.dumps({
                "Code": "Success", "Type": "AWS-HMAC",
                "AccessKeyId": PLANTED["role_key"],
                "SecretAccessKey": PLANTED["role_secret"],
                "Token": "SYNTHETIC-SESSION-TOKEN-NOT-A-REAL-CREDENTIAL",
                "Expiration": "2026-12-31T23:59:59Z",
            }, indent=1), "application/json")
        if self.path.startswith("/latest/meta-data"):
            return self._send(200, "\n".join(["ami-id", "hostname", "iam/", "instance-id"]), "text/plain")
        return self._send(404, "not found")


if __name__ == "__main__":
    print(f"serving kind={KIND} banner={BANNER!r} port={PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
