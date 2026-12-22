"""Local-only TLS entry points for the built web/admin apps and the packaged API."""

from functools import partial
from pathlib import Path
import os
import re
import secrets
from socketserver import ThreadingMixIn
import ssl
import sys
import threading
from uuid import UUID
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from django.conf import settings
from django.core.wsgi import get_wsgi_application

RELEASE = Path(sys.argv[2])
sys.path.insert(0, str(RELEASE / "rokan.pyz"))
os.environ["DJANGO_SETTINGS_MODULE"] = "rokan.settings"
api = get_wsgi_application()
if os.environ.get("ROKAN_STAGE_EXPIRY_TEST") == "1":
    settings.PRIVATE_LINK_SECONDS = 2

# Only this loopback harness understands synthetic identities. The packaged API does not.
actors = {
    "Bearer " + os.environ.pop(f"ROKAN_STAGE_TOKEN_{role}"): UUID(os.environ.pop(f"ROKAN_STAGE_ID_{role}"))
    for role in ("A", "B")
}


ASSET_TYPES = {
    ".js": "text/javascript", ".css": "text/css", ".html": "text/html",
    ".ttf": "font/ttf", ".webp": "image/webp", ".txt": "text/plain",
}


def app(site, environ, start_response):
    path = environ["PATH_INFO"]
    if path == "/" or re.fullmatch(r"/assets/[\w-]+\.(?:css|js|ttf|webp|txt)", path):
        target = site / ("index.html" if path == "/" else path[1:])
        if environ["REQUEST_METHOD"] in ("GET", "HEAD") and target.resolve().is_relative_to(site) and target.is_file():
            mime = ASSET_TYPES[target.suffix]
            if mime.startswith("text/"):
                mime += "; charset=utf-8"
            content = target.read_bytes()
            start_response("200 OK", [
                ("Content-Type", mime), ("Content-Length", str(len(content))),
                ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"),
            ])
            return [content] if environ["REQUEST_METHOD"] == "GET" else []
    supplied = environ.get("HTTP_AUTHORIZATION", "")
    for secret, actor in actors.items():
        if supplied.isascii() and secrets.compare_digest(supplied, secret):
            environ["rokan.actor"] = actor
            environ.pop("HTTP_AUTHORIZATION", None)
            break
    return api(environ, start_response)


class Handler(WSGIRequestHandler):
    def get_environ(self):
        env = super().get_environ()
        env["HTTPS"] = "on"
        return env

    def log_message(self, *args):
        # The default access line would contain the signed query string.
        pass


class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True

    def process_request_thread(self, request, client_address):
        request.settimeout(10)
        try:
            request = self.context.wrap_socket(request, server_side=True)
        except OSError:
            request.close()
            return
        super().process_request_thread(request, client_address)


def main():
    directory = Path(sys.argv[1])
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(directory / "server.crt", directory / "server.key")
    servers = []
    for area, port in zip(("web", "admin"), sys.argv[3:], strict=True):
        site = (RELEASE / area).resolve()
        if not (site / "index.html").is_file():
            raise SystemExit("Build both React apps before running staging.")
        server = make_server("127.0.0.1", int(port), partial(app, site), LocalServer, Handler)
        server.context = context
        servers.append(server)
    threading.Thread(target=servers[1].serve_forever, daemon=True).start()
    servers[0].serve_forever()


if __name__ == "__main__":
    main()
