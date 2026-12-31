"""Catálogo de webs a medida. Solo referencias conocidas; no acepta rutas del navegador."""
from pathlib import Path
import re

# Misma revisión comercial que scripts/build-public.sh.
DEMO_REVISION = "a2a7d06041c8c94b40166df2a967518b90cd9732"
ENTRIES = (
    ("propuesta", "animal-e16d1c257d.html", "Animal", "propuestas/animal-e16d1c257d.html", "/propuestas/animal-e16d1c257d.html"),
    ("propuesta", "honorio-4171b980ec.html", "Honorio", "propuestas/honorio-4171b980ec.html", "/propuestas/honorio-4171b980ec.html"),
    ("propuesta", "negro-bc5e2d1c27.html", "Negro", "propuestas/negro-bc5e2d1c27.html", "/propuestas/negro-bc5e2d1c27.html"),
    ("demo", "barberia-la-esquilada", "Barbería La Esquilada", "catalogo/demos/barberia-la-esquilada.html", "/negocios/proyectos/barberia-la-esquilada/"),
    ("demo", "ferreteria-bulon", "Ferretería Bulón", "catalogo/demos/ferreteria-bulon.html", "/negocios/proyectos/ferreteria-bulon/"),
    ("demo", "yoga-marea", "Yoga Marea", "catalogo/demos/yoga-marea.html", "/negocios/proyectos/yoga-marea/"),
)


def list_entries(root):
    return [{"id": -(i + 1), "origen": kind, "archivo": key, "nombre": name,
             "cliente": "Catálogo", "cliente_id": None, "url": url, "path": url.lstrip("/"),
             "disponible": True, "ejemplo": False, "preview": "", "cantidad_modulos": 0,
             "borrador_estado": "sin_borrador"}
            for i, (kind, key, name, source, url) in enumerate(ENTRIES)
            if Path(root, source).is_file()]


def source_for(s, kind, key):
    entry = next((e for e in ENTRIES if e[0] == kind and e[1] == key), None)
    if not entry:
        raise s.ApiError(404, "La referencia no existe en el catálogo.")
    _, _, name, source, url = entry
    try:
        raw = Path(s.ROOT, source).read_bytes()
        if len(raw) > 4_000_000:
            raise s.ApiError(413, "El HTML supera 4 MB.")
        html = raw.decode("utf-8")
    except (OSError, UnicodeError):
        raise s.ApiError(503, "No está disponible el archivo fuente de la referencia.") from None
    # Mantiene rutas relativas a las imágenes y CSS publicados al abrir el archivo descargado.
    if not re.search(r"<base\b", html, re.IGNORECASE):
        base = '<base href="https://www.lanzate.com.ar' + url + '">'
        html = re.sub(r"(<head(?:\s[^>]*)?>)", lambda m: m.group(1) + "\n" + base, html, count=1, flags=re.IGNORECASE)
    return name, url, html


def assign(s, kind, data):
    client_id = data.get("cliente_id")
    if type(client_id) is not int or client_id <= 0:
        raise s.ApiError(400, "Elegí un cliente válido.")
    name, url, html = source_for(s, kind, data.get("archivo"))
    with s.store("clientes", "landings") as db:
        client = s.find_client(db, client_id)
        taken = {r["slug"] for r in db["landings"] if r["cliente_id"] == client_id}
        n = 1
        while True:
            label = name + (" (referencia)" if n == 1 else " (referencia %d)" % n)
            slug = s.slugify(label)
            if slug not in taken:
                break
            n += 1
        stamp = s.now_ms()
        row = {"id": s.next_id(db["landings"]), "cliente_id": client_id,
               "nombre": label, "slug": slug, "creado": stamp, "actualizado": stamp,
               "html": "", "items": [], "estilo": "", "ejemplo": False,
               "manual_html": True, "referencia_url": url, "borrador_estado": "borrador",
               "borrador_modulos": 0}
        db["landings"].append(row)
    content = {"nombre": label, "cliente_id": client_id, "html": html, "items": []}
    s.draft_workflow.write(s, row["id"], {"contenido": content, "estado": "borrador",
                            "manual_html": True, "revision": stamp, "actualizado": stamp,
                            "aprobada_revision": None})
    return s.draft_workflow.project(s, row["id"])


def download(s, landing_id):
    with s.store("landings", save=False) as db:
        row = s.find_landing(db, landing_id)
        if not row.get("manual_html"):
            raise s.ApiError(404, "No hay una referencia HTML privada.")
    draft = s.draft_workflow.read(s, landing_id)
    if not draft or not draft.get("manual_html"):
        raise s.ApiError(404, "No hay una referencia HTML privada.")
    return row["slug"] + ".html", draft["contenido"]["html"].encode("utf-8")
