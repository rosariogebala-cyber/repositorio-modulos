"""Solicitudes legales: registro privado en el KV existente, sin modificar clientes."""
import datetime
import json
import os
import re
import uuid

PUBLIC = "/api/legal/solicitudes"
PANEL = "/api/legal/panel"
KEY = "lz:legal:v1"
ORIGINS = {"https://www.lanzate.com.ar", "https://lanzate.com.ar", "https://lanzate-mu.vercel.app"}

def validate(data):
    if not isinstance(data, dict):
        raise ValueError()
    tipo = data.get("tipo")
    nombre = data.get("nombre")
    contacto = data.get("contacto")
    ref = data.get("referencia", "")
    if tipo not in ("baja", "arrepentimiento") or not all(isinstance(v, str) for v in (nombre, contacto, ref)):
        raise ValueError()
    nombre, contacto, ref = nombre.strip(), contacto.strip(), ref.strip()
    if not (2 <= len(nombre) <= 120 and 5 <= len(contacto) <= 160 and len(ref) <= 240):
        raise ValueError()
    ident = str(uuid.UUID(data.get("id", "")))
    if uuid.UUID(ident).version != 4:
        raise ValueError()
    return ident, {"tipo": tipo, "nombre": nombre, "contacto": contacto, "referencia": ref}

def code(ident):
    return "LZ-" + ident.upper().replace("-", "")

def read_body(h):
    if h.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
        raise ValueError()
    size = int(h.headers.get("Content-Length", "0"))
    if not 0 < size <= 4000:
        raise ValueError()
    return json.loads(h.rfile.read(size))

def call(record, command):
    result = record.redis([command])
    if not isinstance(result, list) or len(result) != 1:
        raise RuntimeError("storage")
    return result[0]

def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def dispatch(h, method, path, auth, record, counter_add, short_hash):
    def reply(status, payload):
        h.send_json(status, payload)
    if path == PANEL and not auth:
        return reply(401, {"error":"Ingresá con la clave del equipo."})
    if os.environ.get("VERCEL_ENV") == "preview" or not record.online:
        return reply(503, {"error":"Registro no disponible. Usá correo o WhatsApp."})
    if path == PUBLIC:
        if method != "POST":
            return reply(405, {"error":"Método no permitido."})
        if h.headers.get("Origin") not in ORIGINS:
            return reply(403, {"error":"Origen no permitido."})
        try:
            ident, fields = validate(read_body(h))
        except (ValueError, TypeError, AttributeError, OverflowError, RecursionError):
            return reply(400, {"error":"Revisá los datos de la solicitud."})
        try:
            # La clave aleatoria del formulario permite recuperar el mismo recibo ante un reintento.
            existing = call(record, ["HGET", KEY, ident])
            if existing:
                old = json.loads(existing)
                if any(old.get(k) != v for k, v in fields.items()):
                    return reply(409, {"error":"Esta referencia corresponde a otra solicitud. Recargá la página."})
                return reply(200, {"ok":True, "codigo":code(ident)})
            ip_count, total = counter_add(["lz:legal:ip:" + short_hash(h.client_ip()), "lz:legal:global"], 3600)
            if ip_count > 6 or total > 120:
                return reply(429, {"error":"Demasiadas solicitudes. Usá correo o WhatsApp para no demorar el trámite."})
            item = {**fields, "id":ident, "codigo":code(ident), "fecha":utcnow(), "estado":"pendiente"}
            saved = call(record, ["HSETNX", KEY, ident, json.dumps(item, ensure_ascii=False)])
            if saved == 0:
                existing = call(record, ["HGET", KEY, ident])
                if not existing or any(json.loads(existing).get(k) != v for k, v in fields.items()):
                    return reply(409, {"error":"Recargá la página y volvé a intentar."})
            elif saved != 1:
                raise RuntimeError("storage")
            return reply(200, {"ok":True, "codigo":code(ident)})
        except Exception:
            return reply(503, {"error":"No pudimos confirmar el registro. Reintentá o usá correo o WhatsApp."})
    if method == "GET":
        try:
            # HSCAN por lotes; límite explícito sin presentar un listado parcial como completo.
            rows, cursor = [], "0"
            for _ in range(25):
                res = call(record, ["HSCAN", KEY, cursor, "COUNT", "100"])
                cursor, flat = str(res[0]), res[1]
                rows.extend(json.loads(flat[i]) for i in range(1, len(flat), 2))
                if cursor == "0":
                    break
            rows = list({r["id"]:r for r in rows}.values())
            rows.sort(key=lambda x: (x["estado"] != "pendiente", -datetime.datetime.fromisoformat(x["fecha"]).timestamp()))
            return reply(200, {"solicitudes":rows[:250], "parcial":cursor != "0" or len(rows)>250})
        except Exception:
            return reply(503, {"error":"No se pudo consultar el registro."})
    if method != "PUT":
        return reply(405, {"error":"Método no permitido."})
    if not h.headers.get("Origin") or not h.same_origin():
        return reply(403, {"error":"Origen no permitido."})
    try:
        data = read_body(h)
        ident = str(uuid.UUID(data.get("id", "")))
        if data.get("estado") != "atendida":
            raise ValueError()
    except (ValueError, TypeError, AttributeError, OverflowError, RecursionError):
        return reply(400, {"error":"Solicitud inválida."})
    try:
        raw = call(record, ["HGET", KEY, ident])
        if not raw:
            return reply(404, {"error":"Solicitud no encontrada."})
        item = json.loads(raw)
        if item.get("estado") != "atendida":
            item.update(estado="atendida", atendida=utcnow())
            if call(record, ["HSET", KEY, ident, json.dumps(item, ensure_ascii=False)]) not in (0, 1):
                raise RuntimeError("storage")
        return reply(200, {"ok":True})
    except Exception:
        return reply(503, {"error":"No se pudo guardar el estado."})
