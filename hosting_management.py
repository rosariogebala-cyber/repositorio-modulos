"""Registro privado de alojamiento. No publica, contrata, verifica URLs ni cambia DNS."""
import json
import re
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo

STATES = ("sin_configurar", "preparacion", "dns_pendiente", "publicada_externa", "pausada")
PROVIDERS = ("sin_definir", "hostinger", "vercel", "otro")
HOLDERS = ("sin_definir", "cliente", "lanzate")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PRIVATE_ORIGINS = {"lanzate.com.ar", "www.lanzate.com.ar", "lanzate-mu.vercel.app", "lanzate-studio-panel.vercel.app"}


def path(client_id):
    return "alojamientos/%d.json" % int(client_id)


def load(s, client_id):
    raw = s.FILES.read("datos", path(client_id))
    try:
        data = json.loads(raw.decode("utf-8")) if raw else {}
    except (UnicodeError, ValueError):
        raise s.ApiError(500, "No se pudo leer el alojamiento.") from None
    if not isinstance(data, dict) or not isinstance(data.get("webs", {}), dict):
        raise s.ApiError(500, "Formato de alojamiento incorrecto.")
    return {"revision": data.get("revision") or 0, "webs": data.get("webs") or {}}


def for_row(info, row):
    saved = info["webs"].get(str(row["id"]))
    # Un ID reutilizado no debe heredar información de una web eliminada.
    return saved if isinstance(saved, dict) and saved.get("landing_creada") == row.get("creado") else {}


def usable_records(info, rows):
    return [dict(for_row(info, row), landing_id=row["id"], nombre=row["nombre"])
            for row in rows if for_row(info, row)]


def strict_date(s, value, label):
    if not isinstance(value, str):
        raise s.ApiError(400, label + " inválida.")
    if not value:
        return ""
    try:
        if not DATE_RE.fullmatch(value):
            raise ValueError()
        date.fromisoformat(value)
    except ValueError:
        raise s.ApiError(400, label + " inválida.") from None
    return value


def domain(s, value):
    if not isinstance(value, str) or len(value) > 253:
        raise s.ApiError(400, "Dominio inválido.")
    value = value.strip().lower().rstrip(".")
    if not value:
        return ""
    try:
        value = value.encode("idna").decode("ascii")
    except UnicodeError:
        raise s.ApiError(400, "Dominio inválido.") from None
    labels = value.split(".")
    if (len(labels) < 2 or len(value) > 253 or
            not (labels[-1].isalpha() or labels[-1].startswith("xn--")) or
            any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)):
        raise s.ApiError(400, "Ingresá el dominio sin https, rutas ni puerto.")
    if value in PRIVATE_ORIGINS or (value.startswith("lanzate-") and value.endswith(".vercel.app")):
        raise s.ApiError(400, "Usá un dominio independiente del panel de Lánzate.")
    if value.endswith((".localhost", ".local", ".internal", ".test", ".invalid", ".example")):
        raise s.ApiError(400, "Ingresá un dominio público, no una dirección local.")
    return value


def public_url(s, value, hostname):
    if not isinstance(value, str) or len(value) > 1000 or any(ord(c) < 32 for c in value):
        raise s.ApiError(400, "URL inválida.")
    value = value.strip()
    if not value:
        return ""
    try:
        u = urlsplit(value)
        host = domain(s, u.hostname or "")
        if (u.scheme.lower() != "https" or not host or not hostname or u.username is not None or u.password is not None
                or u.port not in (None, 443) or u.query or u.fragment or "\\" in value or any(c.isspace() for c in value)
                or host.removeprefix("www.") != hostname.removeprefix("www.")):
            raise ValueError()
    except ValueError:
        raise s.ApiError(400, "La URL debe ser HTTPS y pertenecer al dominio indicado; sin parámetros ni claves.") from None
    return urlunsplit(("https", host, u.path or "/", "", ""))


def get(s, client_id):
    with s.store("clientes", "landings", save=False) as db:
        s.find_client(db, client_id)
        rows = [row for row in db["landings"] if row["cliente_id"] == client_id]
    info = load(s, client_id)
    result = []
    for row in rows:
        record = for_row(info, row)
        draft = s.draft_workflow.read(s, row["id"]) if row.get("manual_html") else None
        current = draft.get("revision") if draft else None
        approved = bool(draft and draft.get("estado") == "aprobado" and draft.get("aprobada_revision") == current)
        result.append({"landing_id": row["id"], "nombre": row["nombre"], "manual_html": bool(row.get("manual_html")),
                       "publicada_constructor": bool(row.get("html")), "revision_actual": current, "aprobada_actual": approved,
                       "actualizacion_pendiente": bool(record.get("revision_publicada") is not None and current is not None
                                                       and current != record.get("revision_publicada")),
                       "registro": record})
    return {"cliente_id": client_id, "revision": info["revision"], "webs": result}


def save(s, client_id, data):
    landing_id = data.get("landing_id")
    if type(landing_id) is not int or landing_id <= 0:
        raise s.ApiError(400, "Elegí una web válida.")
    with s.store("clientes", "landings", save=False) as db:
        s.find_client(db, client_id)
        row = s.find_landing(db, landing_id)
        if row["cliente_id"] != client_id:
            raise s.ApiError(404, "La web no corresponde a este cliente.")
    info = load(s, client_id)
    if type(data.get("revision")) is not int or data["revision"] != info["revision"]:
        raise s.ApiError(409, "El alojamiento cambió en otra pestaña. Actualizá la ficha.")
    previous = for_row(info, row)
    status, provider, holder = data.get("estado"), data.get("proveedor"), data.get("titular")
    if status not in STATES or provider not in PROVIDERS or holder not in HOLDERS:
        raise s.ApiError(400, "Estado, proveedor o titular inválido.")
    host = domain(s, data.get("dominio", ""))
    url = public_url(s, data.get("url_publica", ""), host)
    other = data.get("otro_proveedor", "")
    if not isinstance(other, str) or len(other) > 80 or any(ord(c) < 32 for c in other):
        raise s.ApiError(400, "Nombre del proveedor inválido.")
    other = other.strip() if provider == "otro" else ""
    if provider == "otro" and not other:
        raise s.ApiError(400, "Indicá el nombre del proveedor.")
    domain_due = strict_date(s, data.get("renovacion_dominio", ""), "Renovación de dominio")
    hosting_due = strict_date(s, data.get("renovacion_hosting", ""), "Renovación de hosting")
    published_date = strict_date(s, data.get("fecha_publicacion", ""), "Fecha de publicación")
    if (domain_due and not host) or (hosting_due and provider == "sin_definir"):
        raise s.ApiError(400, "Registrá el dominio o proveedor antes de indicar su vencimiento.")
    published_revision = previous.get("revision_publicada")
    if status == "publicada_externa":
        if not host or not url or provider == "sin_definir" or not published_date or data.get("confirmado") is not True:
            raise s.ApiError(400, "Confirmá manualmente la web abierta, el proveedor, el dominio, la URL HTTPS y la fecha de publicación.")
        if published_date > datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).date().isoformat():
            raise s.ApiError(400, "La fecha de publicación no puede estar en el futuro.")
        if row.get("manual_html"):
            update = (published_revision is None or previous.get("estado") != "publicada_externa" or
                      previous.get("url_publica") != url or data.get("actualizar_revision") is True)
            if update:
                _, draft = s.manual_html.load(s, landing_id)
                rev = draft.get("revision")
                if data.get("revision_publicar") != rev or not s.manual_html.release_check(s, draft)["lista"]:
                    raise s.ApiError(409, "Primero aprobá y prepará el ZIP de la revisión exacta que publicaste.")
                published_revision = rev
    elif data.get("actualizar_revision") is True:
        raise s.ApiError(400, "Solo registrá una nueva versión si la web está publicada.")
    record = {"landing_creada": row.get("creado"), "estado": status, "proveedor": provider,
              "otro_proveedor": other, "titular": holder, "dominio": host, "url_publica": url,
              "renovacion_dominio": domain_due, "renovacion_hosting": hosting_due, "fecha_publicacion": published_date,
              "revision_publicada": published_revision, "actualizado": s.now_ms()}
    info["webs"][str(landing_id)] = record
    info["revision"] = max(s.now_ms(), info["revision"] + 1)
    s.FILES.write("datos", path(client_id), json.dumps(info, ensure_ascii=False).encode("utf-8"))
    return get(s, client_id)


def remove(s, client_id, row):
    info = load(s, client_id)
    if for_row(info, row):
        info["webs"].pop(str(row["id"]), None)
        info["revision"] = max(s.now_ms(), info["revision"] + 1)
        s.FILES.write("datos", path(client_id), json.dumps(info, ensure_ascii=False).encode("utf-8"))


def alerts(client, records, today):
    result = []
    deadline = (today + timedelta(days=7)).isoformat()
    today_str = today.isoformat()
    for record in records:
        if record.get("estado") == "sin_configurar":
            continue
        for field, label in (("renovacion_dominio", "Dominio"), ("renovacion_hosting", "Hosting")):
            due = record.get(field) or ""
            if not DATE_RE.fullmatch(due) or due > deadline:
                continue
            result.append({"id": "alojamiento:%d:%d:%s" % (client["id"], record["landing_id"], field),
                           "tipo": "alojamiento", "prioridad": 0 if due < today_str else 1 if due == today_str else 3,
                           "cliente_id": client["id"], "cliente": client["nombre"],
                           "titulo": label + (" vencido" if due < today_str else " vence hoy" if due == today_str else " próximo a vencer"),
                           "detalle": "%s · %s" % (record["nombre"], due), "fecha": due,
                           "url": "cliente.html?id=%d#gcHostingTitle" % client["id"]})
    return result
