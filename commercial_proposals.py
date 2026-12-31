"""Presupuestos a medida. Registro privado, sin cobros, mensajes ni contratos automáticos."""
import json
from client_management import check_date


def path(client_id):
    return "propuestas-comerciales/%d.json" % int(client_id)


def verify_client(s, client_id):
    with s.store("clientes", save=False) as db:
        client = s.find_client(db, client_id)
        if s.client_type(client) == "demo" and not s.is_brief_prospect(client):
            raise s.ApiError(400, "Las demos de catálogo no tienen presupuestos comerciales.")


def load(s, client_id):
    raw = s.FILES.read("datos", path(client_id))
    try:
        state = json.loads(raw.decode("utf-8")) if raw else {"revision": 0, "propuestas": []}
        if not isinstance(state, dict) or type(state.get("revision")) is not int or not isinstance(state.get("propuestas"), list):
            raise ValueError("invalid")
        return state
    except (ValueError, UnicodeError):
        raise s.ApiError(500, "No se pudo leer el historial de propuestas.")


def get(s, client_id):
    verify_client(s, client_id)
    return load(s, client_id)


def cleaned(s, data):
    result = {}
    for key, label, limit in (
        ("titulo", "Nombre de la propuesta", 120), ("alcance", "Alcance de implementación", 3000),
        ("mantenimiento", "Mantenimiento mensual", 2000), ("adicionales", "Funcionalidades adicionales", 2000),
        ("condiciones", "Condiciones y forma de pago", 1500), ("plazo", "Plazo previsto", 120)
    ):
        raw = data.get(key, "")
        if not isinstance(raw, str) or len(raw) > limit:
            raise s.ApiError(400, label + " tiene un formato incorrecto o es demasiado largo.")
        result[key] = raw.strip()
    if not result["titulo"]:
        raise s.ApiError(400, "Completá el nombre de la propuesta.")
    moneda = data.get("moneda", "ARS")
    if moneda not in ("ARS", "USD"):
        raise s.ApiError(400, "Elegí ARS o USD.")
    result["moneda"] = moneda
    for key in ("inicial_centavos", "mensual_centavos"):
        value = data.get(key)
        if value is not None and (type(value) is not int or not 0 <= value <= 10**13):
            raise s.ApiError(400, "Los importes deben ser positivos o quedar sin definir.")
        result[key] = value
    result["vigencia"] = check_date(s, data.get("vigencia"), "Vigencia de la propuesta")
    return result


def mutate(s, client_id, payload, create=False):
    if not isinstance(payload, dict):
        raise s.ApiError(400, "Propuesta incorrecta.")
    # Verificar cliente y datos dentro del mismo bloqueo de escritura. GitHub comprueba revisiones de archivos.
    with s.store("clientes", save=False) as db:
        client = s.find_client(db, client_id)
        if s.client_type(client) == "demo" and not s.is_brief_prospect(client):
            raise s.ApiError(400, "Las demos de catálogo no tienen presupuestos comerciales.")
        state = load(s, client_id)
        if type(payload.get("revision")) is not int or payload["revision"] != state["revision"]:
            raise s.ApiError(409, "El presupuesto cambió. Actualizá antes de continuar.")
        now = max(s.now_ms(), state["revision"] + 1)
        rows = state["propuestas"]
        if create:
            if any(p["estado"] == "borrador" for p in rows):
                raise s.ApiError(409, "Ya existe una propuesta en borrador. Guardala o descartala antes de crear otra.")
            if len(rows) >= 100:
                raise s.ApiError(400, "Se alcanzó el límite de propuestas guardadas.")
            row = cleaned(s, payload)
            row.update(id=max([p["id"] for p in rows] or [0]) + 1, estado="borrador", creado=now, actualizado=now)
            rows.append(row)
        else:
            row = next((p for p in rows if type(payload.get("id")) is int and p["id"] == payload["id"]), None)
            if not row:
                raise s.ApiError(404, "No existe esa propuesta.")
            action = payload.get("accion")
            if action == "guardar" and row["estado"] == "borrador":
                row.update(cleaned(s, payload), actualizado=now)
            elif action in ("enviada", "aceptada", "descartada"):
                if payload.get("confirmado") is not True:
                    raise s.ApiError(400, "Confirmá el registro manual del estado.")
                allowed = {"borrador": ("enviada", "descartada"), "enviada": ("aceptada", "descartada")}
                if action not in allowed.get(row["estado"], ()):
                    raise s.ApiError(409, "No se permite ese cambio de estado.")
                if action == "enviada":
                    if not all(row.get(k) for k in ("alcance", "mantenimiento", "condiciones", "inicial_centavos", "mensual_centavos")):
                        raise s.ApiError(400, "Completá alcance, mantenimiento, condiciones e importes antes de registrar el envío.")
                    if any(p["estado"] == "enviada" for p in rows):
                        raise s.ApiError(409, "Ya hay una propuesta enviada pendiente de respuesta. Resolvela primero.")
                row.update(estado=action, actualizado=now)
                row[action + "_fecha"] = now
            else:
                raise s.ApiError(409, "La propuesta ya no se puede editar. Creá un nuevo borrador si cambia el alcance.")
        state["revision"] = now
        s.FILES.write("datos", path(client_id), json.dumps(state, ensure_ascii=False).encode("utf-8"))
    return state
