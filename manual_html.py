"""HTML a medida: almacenamiento privado, control de revisión y preview aislada."""
import re
import hashlib
import io
import json
import zipfile
from urllib.parse import urlsplit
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
    result["creatividad"] = s.default_rules().get("creatividad", {})
    result["creatividad_revision"] = draft.get("creatividad_revision") if (draft.get("creatividad_revision") or {}).get("revision") == draft["revision"] else None
    result["publicacion_independiente"] = release_check(s, draft)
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
        s.creative_review(data, draft)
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


def release_check(s, draft):
    """Preflight conservador: no consulta URLs ni ejecuta JS, el ZIP solo contiene HTML."""
    errors = []
    warnings = [
        "Comprobá enlaces, recursos externos, formularios, métricas y accesibilidad en el dominio final: esta prueba no ejecuta JavaScript ni comprueba la red.",
        "El archivo debe alojarse en un origen independiente del panel, con HTTPS y sin variables de entorno ni cookies administrativas."
    ]
    doc = s.html_dom.document_fromstring(draft["contenido"]["html"])
    if doc.xpath("//base"):
        errors.append("Eliminá <base> y convertí las rutas necesarias en URLs HTTPS públicas o recursos integrados.")
    def inspect_url(value, label, *, resource=False, form=False):
        value = (value or "").strip()
        if not value:
            return
        if value.startswith("#") and not form:
            return
        if resource and value.lower().startswith("data:"):
            if not re.match(r"data:(?:image/|font/|audio/|video/|application/(?:font-|octet-stream))", value, re.I):
                errors.append(label + ": el recurso integrado debe ser una imagen, fuente, audio o video.")
            return
        if not resource and not form and (value in ("/", "./") or value.startswith("?") or value.lower().startswith(("tel:", "mailto:"))):
            return
        try:
            parsed = urlsplit(value)
            safe = parsed.scheme.lower() == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password
            host = (parsed.hostname or "").lower().rstrip(".")
            path = parsed.path.lower()
        except ValueError:
            safe, host, path = False, "", ""
        if not safe or host in ("localhost", "127.0.0.1", "::1"):
            errors.append(label + ": usá una URL HTTPS pública o integrá el recurso; el paquete no incluye archivos relativos.")
        elif (host == "lanzate.com.ar" or host.endswith(".lanzate.com.ar")) and path.startswith(("/api", "/data", "/maquetas", "/dashboard", "/portal")):
            errors.append(label + ": no se permite depender del panel administrativo de Lánzate.")
    attrs = ("src", "poster", "data", "href", "action", "formaction", "background")
    for node in doc.iter():
        if not isinstance(node.tag, str):
            continue
        tag = node.tag.lower()
        for attr in attrs:
            value = node.get(attr)
            if value is None or (attr == "data" and tag != "object"):
                continue
            if attr == "href" and tag not in ("a", "area", "link", "use", "image"):
                continue
            resource = attr in ("src", "poster", "data", "background") or (attr == "href" and tag in ("link", "use", "image"))
            inspect_url(value, tag + "[" + attr + "]", resource=resource, form=attr in ("action", "formaction"))
        for attr in ("srcset", "imagesrcset"):
            if node.get(attr):
                v = node.get(attr)
                if "data:" in v.lower():
                    errors.append(tag + "[" + attr + "]: usá una imagen integrada en src o URLs HTTPS en srcset.")
                else:
                    for candidate in v.split(","):
                        if candidate.strip():
                            inspect_url(candidate.split()[0], tag + "[" + attr + "]", resource=True)
        style = node.get("style", "")
        if tag == "style":
            style += "\n" + (node.text or "")
        for match in re.finditer(r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)]*))\s*\)", style, re.I):
            inspect_url(next((v for v in match.groups() if v is not None), ""), "CSS url()", resource=True)
        for match in re.finditer(r"@import\s+['\"]([^'\"]+)['\"]", style, re.I):
            inspect_url(match.group(1), "CSS @import", resource=True)
    if doc.xpath("//form[not(@action) or not(normalize-space(@action))]"):
        warnings.append("Hay formularios sin action: verificá que su JavaScript envíe a un servicio propio y no al panel.")
    if doc.xpath("//script"):
        warnings.append("Revisá el JavaScript (importaciones dinámicas y llamadas fetch): nunca incluyas claves privadas ni rutas administrativas.")
    errors = list(dict.fromkeys(errors))
    approved = draft["estado"] == "aprobado" and draft.get("aprobada_revision") == draft["revision"]
    return {"lista": approved and not errors, "errores": errors, "advertencias": warnings}


def release_package(s, landing_id, revision):
    row, draft = load(s, landing_id)
    if str(draft["revision"]) != revision or draft["estado"] != "aprobado" or draft.get("aprobada_revision") != draft["revision"]:
        raise s.ApiError(409, "Solo se prepara un paquete de la revisión aprobada vigente.")
    check = release_check(s, draft)
    if check["errores"]:
        raise s.ApiError(409, "Preparación incompleta: " + "; ".join(check["errores"][:6]))
    raw = draft["contenido"]["html"].encode("utf-8")
    manifest = {"archivo": "public/index.html", "revision": draft["revision"],
                "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    instructions = """LANZATE — Paquete web estático
1. Descomprimí este ZIP. Subí SOLO el contenido de la carpeta public al directorio web de un alojamiento independiente.
2. Usá un dominio de cliente u origen independiente de la administración de Lánzate, con HTTPS. No uses el dominio del panel ni su carpeta de landings.
3. Confirmá que el HTML coincide con VERSION.json. El hash SHA-256 identifica exactamente la revisión aprobada.
4. Probá la web real en computadora y móvil: imágenes, fuentes, navegación, formularios, analítica, consentimiento, SEO y accesibilidad.
5. El ZIP no crea ni publica un alojamiento ni agrega credenciales, DNS, servicios de backend o archivos JS/CSS separados. Verificá que tu HTML original no contenga credenciales privadas.
6. Conservá este ZIP fuera del directorio público para poder volver a la versión anterior de tu web.
"""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("public/index.html", raw)
        archive.writestr("VERSION.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        archive.writestr("LEEME.txt", instructions)
    return row["slug"] + "-publicacion.zip", out.getvalue()
