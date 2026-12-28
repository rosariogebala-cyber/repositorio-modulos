"""Acceso desde la sesión del equipo. Nunca se reenvían cookies al servicio de Studio."""
import http.client
import json
import os

ROUTES = {"/api/studio/briefs": "/api/briefs", "/api/studio/estadisticas": "/api/panel"}


def dispatch(handler, method, path, query, authenticated):
    if not authenticated:
        return handler.send_json(401, {"error": "auth"})
    origin = handler.headers.get("Origin")
    if (origin and origin != "https://" + handler.headers.get("Host", "")) or (method == "PUT" and not origin):
        return handler.send_json(403, {"error": "origin"})
    target = ROUTES[path]
    if method != "GET" and not (method == "PUT" and target == "/api/briefs"):
        return handler.send_json(405, {"error": "method"})
    secret = os.environ.get("LANZATE_STUDIO_BRIDGE", "")
    if os.environ.get("VERCEL_ENV") != "production" or len(secret) < 48:
        return handler.send_json(503, {"error": "not_configured"})
    body = None
    if method == "PUT":
        if handler.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return handler.send_json(415, {"error": "invalid"})
        try:
            size = int(handler.headers.get("Content-Length", "0"))
            if not 0 < size <= 16000:
                return handler.send_json(413, {"error": "size"})
            body = handler.rfile.read(size)
            if not isinstance(json.loads(body.decode("utf8")), dict):
                raise ValueError()
        except (ValueError, RecursionError):
            return handler.send_json(400, {"error": "invalid"})
    elif target == "/api/briefs":
        try:
            offset = int(query.get("offset", ["0"])[0])
            if not 0 <= offset <= 10000000:
                raise ValueError()
        except ValueError:
            return handler.send_json(400, {"error": "invalid"})
        target += "?limit=50&offset=%d" % offset

    conn = http.client.HTTPSConnection("lanzate-studio-panel.vercel.app", timeout=14)
    try:
        conn.request("PATCH" if method == "PUT" else "GET", target, body,
                     {"Content-Type": "application/json", "X-Lanzate-Bridge": secret})
        response = conn.getresponse()
        if response.status in (400, 409, 413):
            return handler.send_json(response.status, {"error": {400:"invalid",409:"conflict",413:"size"}[response.status]})
        if response.status != 200:
            raise ValueError()
        result = json.loads(response.read(4000000))
        if not isinstance(result, dict):
            raise ValueError()
    except (ValueError, OSError, http.client.HTTPException, RecursionError):
        return handler.send_json(502, {"error": "storage"})
    finally:
        conn.close()
    handler.send_json(200, result)
