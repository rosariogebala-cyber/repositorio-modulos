"""Posibles clientes de Lanzate: prospectos de Studio (agencias) y de Negocios (comercios locales).

Datos privados en el repo de datos (prospectos/prospectos.json). Cada prospecto guarda su estado, el próximo
paso y un historial de acciones (mensajes, llamadas, notas). La búsqueda semanal puede sumar filas al mismo
archivo; nunca se borran ni se pisan filas existentes desde fuera del panel.
"""
import json
import re
from datetime import date

PATH = "prospectos/prospectos.json"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LINEAS = ("studio", "negocios")
ESTADOS = ("por_contactar", "contactado", "respondio", "propuesta", "cliente", "descartado")
PRIORIDADES = ("", "alta", "media", "baja")
ACCIONES = ("nota", "email", "whatsapp", "llamada", "linkedin", "reunion", "propuesta")
TEXT_FIELDS = {"nombre": 120, "rubro": 120, "contacto": 120, "email": 160, "telefono": 40, "sitio": 300,
               "instagram": 120, "linkedin": 300, "ubicacion": 120, "que_ofrecer": 300, "proximo_paso": 200,
               "notas": 1500, "origen": 120}
MAX_ACCIONES = 200


def load(s):
    raw = s.FILES.read("datos", PATH)
    try:
        data = json.loads(raw.decode("utf-8")) if raw else {}
    except (UnicodeError, ValueError):
        raise s.ApiError(500, "La lista de posibles clientes no se pudo leer.")
    if not isinstance(data, dict) or not isinstance(data.get("prospectos", []), list):
        raise s.ApiError(500, "La lista de posibles clientes tiene un formato incorrecto.")
    return {"revision": data.get("revision") or 0, "prospectos": data.get("prospectos") or []}


def save(s, data):
    data["revision"] = max(s.now_ms(), (data.get("revision") or 0) + 1)
    s.FILES.write("datos", PATH, json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))


def check_date(s, value, label):
    value = str(value or "").strip()
    if not value:
        return ""
    if not DATE_RE.fullmatch(value):
        raise s.ApiError(400, label + " debe tener formato AAAA-MM-DD.")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise s.ApiError(400, label + " no es una fecha válida.")
    return value


def clean(s, payload, previous=None):
    if not isinstance(payload, dict):
        raise s.ApiError(400, "Datos incorrectos.")
    row = dict(previous or {})
    for key, limit in TEXT_FIELDS.items():
        if key in payload or previous is None:
            row[key] = " ".join(str(payload.get(key) or "").split())[:limit] if key != "notas" else str(payload.get(key) or "").strip()[:limit]
    if not row.get("nombre"):
        raise s.ApiError(400, "Completá el nombre del posible cliente.")
    if row.get("email") and not s.EMAIL_RE.match(row["email"]):
        raise s.ApiError(400, "El email no es válido.")
    for key, allowed, default, label in (("linea", LINEAS, "negocios", "La línea"),
                                         ("estado", ESTADOS, "por_contactar", "El estado"),
                                         ("prioridad", PRIORIDADES, "", "La prioridad")):
        if key in payload or previous is None:
            value = str(payload.get(key) or default).strip()
            if value not in allowed:
                raise s.ApiError(400, label + " no es válida.")
            row[key] = value
    if "fecha_proximo" in payload or previous is None:
        row["fecha_proximo"] = check_date(s, payload.get("fecha_proximo"), "La fecha del próximo paso")
    return row


def summary(rows):
    today = date.today().isoformat()
    counts = {estado: 0 for estado in ESTADOS}
    overdue = 0
    for row in rows:
        counts[row.get("estado") or "por_contactar"] = counts.get(row.get("estado") or "por_contactar", 0) + 1
        if row.get("fecha_proximo") and row["fecha_proximo"] < today and row.get("estado") not in ("cliente", "descartado"):
            overdue += 1
    return {"total": len(rows), "estados": counts, "vencidos": overdue}


def listing(s):
    data = load(s)
    rows = sorted(data["prospectos"], key=lambda r: (r.get("estado") in ("cliente", "descartado"),
                                                       r.get("fecha_proximo") or "9999", -(r.get("actualizado") or 0)))
    return {"revision": data["revision"], "prospectos": rows, "resumen": summary(rows)}


def find(s, data, prospect_id):
    for row in data["prospectos"]:
        if row.get("id") == prospect_id:
            return row
    raise s.ApiError(404, "Ese posible cliente ya no existe.")


def check_revision(s, row, payload):
    if "actualizado" in payload and payload.get("actualizado") != row.get("actualizado"):
        raise s.ApiError(409, "Este posible cliente cambió en otra pestaña. Volvé a cargar la lista.")


def create(s, payload):
    with s._lock:
        data = load(s)
        row = clean(s, payload)
        name = row["nombre"].lower()
        if any((r.get("nombre") or "").lower() == name and r.get("linea") == row["linea"] for r in data["prospectos"]):
            raise s.ApiError(409, "«%s» ya está en la lista." % row["nombre"])
        row["id"] = max([r.get("id") or 0 for r in data["prospectos"]] or [0]) + 1
        row["acciones"] = []
        row["ultimo_contacto"] = ""
        row["cliente_id"] = None
        row["creado"] = row["actualizado"] = s.now_ms()
        data["prospectos"].append(row)
        save(s, data)
        return row


def update(s, prospect_id, payload):
    with s._lock:
        data = load(s)
        row = find(s, data, prospect_id)
        check_revision(s, row, payload or {})
        row.update(clean(s, payload, row))
        row["actualizado"] = s.now_ms()
        save(s, data)
        return row


def link_demo(s, prospect_id, client_id, nombre):
    """Anota en el posible cliente la demo armada para él (cliente demo) y lo deja en el historial."""
    with s._lock:
        data = load(s)
        row = find(s, data, prospect_id)
        row["demo_cliente_id"] = int(client_id)
        row.setdefault("acciones", []).insert(0, {"fecha": date.today().isoformat(), "tipo": "nota",
                                                  "texto": "Se armó una demo: «%s» (Mis demos)." % nombre[:120], "creado": s.now_ms()})
        del row["acciones"][MAX_ACCIONES:]
        row["actualizado"] = s.now_ms()
        save(s, data)
        return row


def delete(s, prospect_id):
    with s._lock:
        data = load(s)
        row = find(s, data, prospect_id)
        data["prospectos"].remove(row)
        save(s, data)
        return row["nombre"]


def add_action(s, prospect_id, payload):
    if not isinstance(payload, dict):
        raise s.ApiError(400, "Acción incorrecta.")
    tipo = str(payload.get("tipo") or "nota")
    if tipo not in ACCIONES:
        raise s.ApiError(400, "El tipo de acción no es válido.")
    texto = str(payload.get("texto") or "").strip()[:1000]
    if not texto:
        raise s.ApiError(400, "Escribí qué pasó.")
    fecha = check_date(s, payload.get("fecha"), "La fecha") or date.today().isoformat()
    with s._lock:
        data = load(s)
        row = find(s, data, prospect_id)
        row.setdefault("acciones", []).insert(0, {"fecha": fecha, "tipo": tipo, "texto": texto, "creado": s.now_ms()})
        row["acciones"] = row["acciones"][:MAX_ACCIONES]
        if tipo != "nota":
            row["ultimo_contacto"] = max(row.get("ultimo_contacto") or "", fecha)
            if row.get("estado") == "por_contactar":
                row["estado"] = "contactado"
        if tipo == "propuesta" and row.get("estado") in ("por_contactar", "contactado", "respondio"):
            row["estado"] = "propuesta"
        for key in ("proximo_paso", "fecha_proximo"):
            if key in payload:
                row.update({key: clean(s, {"nombre": row["nombre"], key: payload.get(key)}, row)[key]})
        row["actualizado"] = s.now_ms()
        save(s, data)
        return row


def convert(s, prospect_id):
    """Pasa un posible cliente a Clientes con los datos que ya tenemos. No crea landings ni planes."""
    with s._lock:
        data = load(s)
        row = find(s, data, prospect_id)
        if row.get("cliente_id"):
            raise s.ApiError(409, "«%s» ya es cliente." % row["nombre"])
    # Solo pasan los datos que Clientes acepta tal cual; lo demás queda en las notas para completarlo a mano.
    phone = re.sub(r"[ ()-]", "", row.get("telefono") or "")
    phone = phone if re.fullmatch(r"\+[1-9][0-9]{7,14}", phone) else ""
    site = s.legal_url(row.get("sitio") or "")
    extra = [label + ": " + row[key] for key, label in (("telefono", "Teléfono"), ("sitio", "Sitio"))
             if row.get(key) and not (phone if key == "telefono" else site)]
    notes = "\n".join(filter(None, [row.get("notas") or ""] + extra))
    client = s.create_client({"nombre": row["nombre"], "rubro": row.get("rubro") or "", "contacto": row.get("contacto") or "",
                              "email": row.get("email") or "", "telefono": phone, "sitio": site,
                              "instagram": row.get("instagram") or "", "notas": notes, "tipo_cliente": "real"})
    with s._lock:
        data = load(s)
        row = find(s, data, prospect_id)
        row["cliente_id"] = client["id"]
        row["estado"] = "cliente"
        row.setdefault("acciones", []).insert(0, {"fecha": date.today().isoformat(), "tipo": "nota",
                                                  "texto": "Pasó a Clientes.", "creado": s.now_ms()})
        row["actualizado"] = s.now_ms()
        save(s, data)
        return {"prospecto": row, "cliente": client}
