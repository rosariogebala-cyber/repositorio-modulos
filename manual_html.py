"""HTML a medida: almacenamiento privado, control de revisión y preview aislada."""
import re
from collections import Counter

MAX_HTML = 2_000_000
# El documento no comparte origen con el panel, no puede enviar formularios ni hacer fetch.
# Solo se habilitan recursos visuales conocidos y librerías de animación de los demos.
PREVIEW_CSP = (
    "sandbox allow-scripts; default-src 'none'; "
    "script-src 'unsafe-inline' https://cdn.jsdelivr.net/npm/ https://www.lanzate.com.ar/negocios/proyectos/compartido/; "
    "style-src 'unsafe-inline' https://cdn.jsdelivr.net/npm/ https://fonts.googleapis.com https://www.lanzate.com.ar/negocios/; "
    "img-src data: blob: https://www.lanzate.com.ar/negocios/ https://www.lanzate.com.ar/maquetas/img/ https://www.lanzate.com.ar/img/ https://www.lanzate.com.ar/assets/; "
    "font-src data: https://fonts.gstatic.com https://cdn.jsdelivr.net/npm/ https://www.lanzate.com.ar/negocios/; "
    "media-src data: blob: https://www.lanzate.com.ar/negocios/; "
    "connect-src 'none'; form-action 'none'; frame-src 'none'; object-src 'none'; "
    "base-uri https://www.lanzate.com.ar; frame-ancestors 'self'"
)


def validate_html(s, value):
    if not isinstance(value, str) or not value.strip():
        raise s.ApiError(400, "Subí un archivo HTML completo.")
    try:
        size = len(value.encode("utf-8"))
    except UnicodeError:
        raise s.ApiError(400, "El HTML no tiene una codificación UTF-8 válida.") from None
    if size > MAX_HTML:
        raise s.ApiError(413, "El HTML debe pesar como máximo 2 MB.")
    if "\x00" in value or not re.search(r"<html(?:\s|>)", value, re.I) or not re.search(r"<body(?:\s|>)", value, re.I):
        raise s.ApiError(400, "Se necesita un documento HTML completo con html y body.")
    return value


def load(s, landing_id):
    with s.store("landings", save=False) as db:
        row = s.find_landing(db, landing_id)
        if not row.get("manual_html") or row.get("html"):
            raise s.ApiError(404, "No hay una web HTML privada.")
    draft = s.draft_workflow.read(s, landing_id)
    if not draft or not draft.get("manual_html"):
        raise s.ApiError(404, "No hay un borrador HTML privado.")
    return row, draft


def create(s, data):
    client_id, name = data.get("cliente_id"), data.get("nombre")
    if type(client_id) is not int or client_id <= 0:
        raise s.ApiError(400, "Elegí un cliente válido.")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        raise s.ApiError(400, "Ingresá un nombre de hasta 100 caracteres.")
    name = name.strip()
    source = validate_html(s, data.get("html"))
    slug = s.slugify(name)
    with s.store("clientes", "landings") as db:
        s.find_client(db, client_id)
        if any(r["cliente_id"] == client_id and r["slug"] == slug for r in db["landings"]):
            raise s.ApiError(409, "Ya existe una landing con ese nombre para este cliente.")
        stamp = s.now_ms()
        row = {"id": s.next_id(db["landings"]), "cliente_id": client_id, "nombre": name,
               "slug": slug, "creado": stamp, "actualizado": stamp, "html": "",
               "items": [], "estilo": "", "ejemplo": False, "manual_html": True,
               "referencia_url": "", "borrador_estado": "borrador", "borrador_modulos": 0}
        db["landings"].append(row)
    s.draft_workflow.write(s, row["id"], {"contenido": {"nombre": name, "cliente_id": client_id,
                          "html": source, "items": []}, "estado": "borrador", "manual_html": True,
                          "adaptado": True, "revision": stamp, "actualizado": stamp, "aprobada_revision": None})
    return s.draft_workflow.project(s, row["id"])


def check_revision(s, draft, data):
    if type(data.get("revision")) is not int or data["revision"] != draft["revision"]:
        raise s.ApiError(409, "El HTML cambió desde que lo abriste. Actualizá y reintentá.")


def save(s, landing_id, data):
    row, draft = load(s, landing_id)
    check_revision(s, draft, data)
    source = validate_html(s, data.get("html"))
    if source == draft["contenido"]["html"]:
        return s.draft_workflow.project(s, landing_id)
    stamp = max(s.now_ms(), draft["revision"] + 1)
    draft["contenido"]["html"] = source
    draft.update(adaptado=True, estado="borrador", revision=stamp, actualizado=stamp, aprobada_revision=None)
    s.draft_workflow.write(s, landing_id, draft)
    with s.store("landings") as db:
        row = s.find_landing(db, landing_id)
        row.update(borrador_estado="borrador", actualizado=stamp)
    return s.draft_workflow.project(s, landing_id)


def analyze(s, draft):
    errors, warnings = [], []
    source = draft["contenido"]["html"]
    if not draft.get("adaptado"):
        errors.append("Subí una versión adaptada para este cliente antes de enviarla a revisión.")
    try:
        doc = s.html_dom.document_fromstring(source)
    except (ValueError, TypeError):
        return {"errores": ["El HTML no se pudo interpretar."], "advertencias": []}
    errors.extend(s.published_structure_errors(source))
    if len(doc.xpath("//h1")) != 1:
        errors.append("Debe existir un único H1 en toda la página.")
    if not doc.xpath("/html[normalize-space(@lang)]"):
        errors.append("Indicá el idioma del documento con html lang.")
    if not doc.xpath("//head/title[normalize-space(.)]"):
        errors.append("Falta un title descriptivo.")
    if not doc.xpath("//head/meta[@name='description' and normalize-space(@content)]"):
        errors.append("Falta la descripción SEO.")
    if not doc.xpath("//head/meta[@name='viewport' and normalize-space(@content)]"):
        errors.append("Falta la configuración viewport para móviles.")
    if any(n > 1 for n in Counter(doc.xpath("//*[@id]/@id")).values()):
        errors.append("Hay identificadores HTML duplicados.")
    if doc.xpath("//meta[translate(@http-equiv,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='refresh']"):
        errors.append("Eliminá las redirecciones automáticas con meta refresh.")
    if any(v.strip().lower().startswith("javascript:") for v in doc.xpath("//a/@href")):
        errors.append("Reemplazá enlaces javascript: por destinos o botones seguros.")
    if s.DEMO_PLACEHOLDERS.search(source):
        errors.append("Hay textos o datos de ejemplo que deben reemplazarse.")
    if doc.xpath("//base"):
        warnings.append("Revisá el base URL y las rutas de recursos antes de usar un dominio propio.")
    if doc.xpath("//form"):
        warnings.append("Verificá los destinos del formulario; los envíos están deshabilitados en la vista privada.")
    if doc.xpath("//script[@src]"):
        warnings.append("Confirmá las dependencias externas y sus licencias. Algunas se bloquean en la vista privada.")
    if len(source.encode("utf-8")) > 1_000_000:
        warnings.append("El HTML supera 1 MB: revisá imágenes y rendimiento.")
    warnings.append("Revisá manualmente los datos de contacto, derechos de imágenes, enlaces, responsive y accesibilidad visual.")
    return {"errores": list(dict.fromkeys(errors)), "advertencias": warnings}


def qa(s, landing_id):
    _, draft = load(s, landing_id)
    result = analyze(s, draft)
    result.update(estado=draft["estado"], revision=draft["revision"], adaptado=bool(draft.get("adaptado")),
                  apto_para_revision=not result["errores"], exportacion_aprobada=draft["estado"]=="aprobado" and draft.get("aprobada_revision")==draft["revision"])
    return result


def move(s, landing_id, action, data):
    _, draft = load(s, landing_id)
    if action == "publicar":
        raise s.ApiError(409, "HTML a medida: publicación directa bloqueada. Exportá la versión aprobada para un alojamiento aislado.")
    check_revision(s, draft, data)
    result = analyze(s, draft)
    if result["errores"]:
        raise s.ApiError(400, "Corregí antes de revisar: " + "; ".join(result["errores"][:6]))
    if action == "revision" and draft["estado"] == "borrador":
        draft["estado"] = "revision"
    elif action == "aprobar" and draft["estado"] == "revision" and data.get("confirmado") is True:
        draft.update(estado="aprobado", aprobada_revision=draft["revision"], aprobada_fecha=s.now_ms())
    else:
        raise s.ApiError(409, "Primero enviá a revisión y confirmá la revisión humana.")
    s.draft_workflow.write(s, landing_id, draft)
    with s.store("landings") as db:
        row = s.find_landing(db, landing_id)
        row["borrador_estado"] = draft["estado"]
    return s.draft_workflow.project(s, landing_id)


def preview(s, landing_id):
    _, draft = load(s, landing_id)
    # Evita que una referencia con meta refresh navegue el iframe automáticamente.
    doc = s.html_dom.document_fromstring(draft["contenido"]["html"])
    for node in doc.xpath("//meta[translate(@http-equiv,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='refresh']"):
        node.getparent().remove(node)
    return s.html_dom.tostring(doc, method="html", encoding="utf-8", doctype="<!doctype html>")


def approved_download(s, landing_id, revision):
    row, draft = load(s, landing_id)
    if str(draft["revision"]) != revision or draft.get("estado") != "aprobado" or draft.get("aprobada_revision") != draft["revision"]:
        raise s.ApiError(409, "La versión aprobada cambió. Actualizá el control de calidad.")
    return row["slug"] + ".html", draft["contenido"]["html"].encode("utf-8")
