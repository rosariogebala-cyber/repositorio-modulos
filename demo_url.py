"""Demo desde una URL (sin IA): lee la web pública de un comercio, o un texto pegado, y arma su perfil.

Seguridad
- Solo http/https, puertos 80/443, sin usuario ni contraseña en la URL.
- Cada conexión (también en las redirecciones) se valida contra la IP real a la que se conectó: nada de
  localhost, redes privadas, link-local (metadatos de la nube) ni direcciones reservadas.
- Tiempo y tamaño acotados. Solo HTML o texto.
- El contenido es un dato: nunca se ejecuta ni se interpreta como instrucción. Lo oculto (scripts, estilos,
  elementos hidden / display:none / aria-hidden) no se lee. Se devuelve texto plano recortado, nunca HTML.

Cada dato trae su fuente (fuentes[campo]) para que en el panel se vea de dónde salió.
"""
import base64
import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
from datetime import date
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin, urlsplit

TIMEOUT = 8
TOTAL_TIME = 15
MAX_BYTES = 1_500_000
MAX_IMAGE = 600_000
MAX_REDIRECTS = 3
MAX_TEXT = 20_000
USER_AGENT = "Mozilla/5.0 (compatible; LanzateDemo/1.0; +https://lanzate.com.ar)"
BLOCKED_HOSTS = re.compile(r"(^|\.)(localhost|local|internal|intranet|lan|home|corp|localdomain)$", re.I)
HTML_TYPES = ("text/html", "application/xhtml+xml", "text/plain")
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/svg+xml"}

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
SKIP = {"script", "style", "noscript", "template", "svg", "iframe", "object", "canvas", "select", "button"}
CAPTURE = {"title", "h1", "h2", "h3", "li", "p", "a"}
CHROME = {"nav", "footer", "header", "aside", "form"}

SCHEMA_RUBROS = {
    "restaurant": "restaurante comida", "cafeorcoffeeshop": "café", "bakery": "panadería", "foodestablishment": "gastronomía",
    "barorpub": "bar", "dentist": "odontología consultorio", "medicalclinic": "clínica médica", "physician": "médico consultorio",
    "medicalbusiness": "salud consultorio", "beautysalon": "estética belleza", "hairsalon": "peluquería", "dayspa": "spa estética",
    "nailsalon": "uñas estética", "healthandbeautybusiness": "belleza estética", "exercisegym": "gimnasio fitness",
    "sportsactivitylocation": "deporte club", "realestateagent": "inmobiliaria propiedades", "autorepair": "taller mecánico autos",
    "autodealer": "autos", "veterinarycare": "veterinaria mascotas", "petstore": "mascotas", "travelagency": "agencia de viajes turismo",
    "lodgingbusiness": "hotel turismo", "hotel": "hotel turismo", "florist": "flores regalos", "legalservice": "abogado estudio",
    "attorney": "abogado estudio", "accountingservice": "contador estudio", "educationalorganization": "educación academia",
    "school": "escuela educación", "electronicsstore": "electrónica", "homeandconstructionbusiness": "hogar mantenimiento",
    "museum": "museo arte cultura", "artgallery": "galería arte", "nightclub": "vida nocturna música",
}
GENERIC = re.compile(r"^(inicio|home|contacto|contactanos|contáctanos|nosotros|menú|menu|ver más|leer más|seguinos|"
                     r"redes|enviar|buscar|carrito|mi cuenta|ingresar|iniciar sesión|suscribite|newsletter|.*©.*)$", re.I)
DAYS = r"(?:lun(?:es)?|mar(?:tes)?|mi[eé]r(?:coles)?|jue(?:ves)?|vie(?:rnes)?|s[aá]b(?:ado)?|dom(?:ingo)?)"
HOUR = r"\d{1,2}(?:[:.]\d{2})?"
HOURS_RE = re.compile(DAYS + r"[^.\n|]{0,40}?" + HOUR + r"\s*(?:h|hs|hrs)?\.?\s*(?:a|-|–|—|hasta)\s*" + HOUR + r"\s*(?:h|hs|hrs)?", re.I)
ADDRESS_RE = re.compile(r"\b(?:Av(?:enida|da)?\.?|Calle|Bv\.?|Boulevard|Pje\.?|Pasaje|Diagonal)\s+[A-ZÁÉÍÓÚÑ0-9][\wÁÉÍÓÚÑáéíóúñ.' ]{1,40}?\s\d{1,5}"
                        r"(?:\s*,\s*[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ ]{2,30})?")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?:(?:\+|00)\s?54\s?9?|\b0)?\s?\(?\d{2,4}\)?[\s.-]?(?:15[\s.-]?)?\d{3,4}[\s.-]?\d{4}\b")
HEX_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
NOISE_EMAIL = re.compile(r"example\.|sentry|wixpress|@2x|\.(png|jpe?g|webp|gif|svg)$", re.I)


class FetchError(Exception):
    pass


# --- Lectura segura ----------------------------------------------------------------

def public_address(ip):
    addr = ipaddress.ip_address(ip.split("%", 1)[0])
    if addr.version == 6 and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_global and not addr.is_multicast


def check_url(value):
    """Valida la forma de la URL y que el nombre resuelva solo a IPs públicas. Devuelve la URL partida."""
    value = (value or "").strip()
    if not value or len(value) > 2000 or any(c.isspace() or ord(c) < 32 for c in value):
        raise FetchError("Pegá una dirección web válida.")
    if re.match(r"^[a-z][a-z0-9+.-]*:(?!\d)", value, re.I) and not re.match(r"^https?://", value, re.I):
        raise FetchError("Solo se pueden leer direcciones http:// o https:// públicas.")
    if not re.match(r"^https?://", value, re.I):
        value = "https://" + value
    parts = urlsplit(value)
    host = (parts.hostname or "").rstrip(".")
    if parts.scheme.lower() not in ("http", "https") or not host or parts.username or parts.password:
        raise FetchError("Solo se pueden leer direcciones http:// o https:// públicas.")
    try:
        port = parts.port
    except ValueError:
        raise FetchError("La dirección tiene un puerto inválido.")
    if port not in (None, 80, 443):
        raise FetchError("Solo se pueden leer webs en los puertos habituales.")
    try:
        literal = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        literal = None
    if literal is not None and not public_address(str(literal)):
        raise FetchError("Esa dirección es interna y no se puede leer.")
    if literal is None and ("." not in host or BLOCKED_HOSTS.search(host)):
        raise FetchError("Esa dirección es interna y no se puede leer.")
    try:
        infos = socket.getaddrinfo(host, port or (443 if parts.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):  # En Vercel un dominio que no existe puede dar EBUSY en vez de gaierror.
        raise FetchError("No encontramos esa web. Revisá la dirección.")
    if not infos or any(not public_address(info[4][0]) for info in infos):
        raise FetchError("Esa dirección es interna y no se puede leer.")
    return value, parts


def _guard(sock):
    peer = sock.getpeername()[0]
    if not public_address(peer):
        sock.close()
        raise FetchError("Esa dirección es interna y no se puede leer.")


class _HTTP(http.client.HTTPConnection):
    def connect(self):
        super().connect()
        _guard(self.sock)


class _HTTPS(http.client.HTTPSConnection):
    def connect(self):
        # Igual que HTTPSConnection.connect, pero valida la IP antes del TLS.
        http.client.HTTPConnection.connect(self)
        _guard(self.sock)
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


def fetch(url, accept=HTML_TYPES, limit=MAX_BYTES):
    """GET acotado. Devuelve (url_final, content_type, bytes). Valida cada salto de redirección."""
    current = url
    deadline = time.monotonic() + TOTAL_TIME
    for _ in range(MAX_REDIRECTS + 1):
        current, parts = check_url(current)
        cls = _HTTPS if parts.scheme.lower() == "https" else _HTTP
        path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
        conn = None
        try:
            kwargs = {"timeout": TIMEOUT}
            if cls is _HTTPS:
                kwargs["context"] = ssl.create_default_context()
            conn = cls(parts.hostname, parts.port, **kwargs)
            conn.request("GET", path, headers={"User-Agent": USER_AGENT, "Accept": ", ".join(accept) + ";q=0.9, */*;q=0.1",
                                               "Accept-Language": "es-AR,es;q=0.9"})
            res = conn.getresponse()
            if res.status in (301, 302, 303, 307, 308):
                location = res.getheader("Location")
                if not location:
                    raise FetchError("La web redirige a ningún lado.")
                current = urljoin(current, location)
                continue
            if res.status >= 400:
                raise FetchError("La web respondió con error %d." % res.status)
            ctype = (res.getheader("Content-Type") or "").split(";")[0].strip().lower()
            if ctype not in accept:
                raise FetchError("Esa dirección no es una página web que se pueda leer.")
            length = res.getheader("Content-Length")
            if length and length.isdigit() and int(length) > limit:
                raise FetchError("La página es demasiado grande para leerla.")
            # Tope de tiempo total, no solo por lectura: una web que manda de a poco no puede colgar el pedido.
            chunks, size = [], 0
            while size <= limit:
                if time.monotonic() > deadline:
                    raise FetchError("La web tardó demasiado en responder.")
                chunk = res.read(min(65536, limit + 1 - size))
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
            body = b"".join(chunks)[:limit]
            return current, (res.getheader("Content-Type") or ctype), body
        except FetchError:
            raise
        except (OSError, http.client.HTTPException, ssl.SSLError):
            raise FetchError("No pudimos leer la web (no respondió a tiempo o rechazó la conexión).")
        finally:
            if conn is not None:
                conn.close()
    raise FetchError("La web redirige demasiadas veces.")


def decode(body, content_type):
    charset = ""
    match = re.search(r"charset=([\w-]+)", content_type or "", re.I) or re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:4000], re.I)
    if match:
        charset = match.group(1).decode() if isinstance(match.group(1), bytes) else match.group(1)
    try:
        return body.decode(charset or "utf-8", errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


# --- Extracción --------------------------------------------------------------------

def clean(text, limit=300):
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f​-‏ -‮]", " ", str(text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit].rstrip()


def hidden(attrs):
    style = (attrs.get("style") or "").replace(" ", "").lower()
    return ("hidden" in attrs or (attrs.get("aria-hidden") or "").lower() == "true" or attrs.get("type") == "hidden"
            or "display:none" in style or "visibility:hidden" in style or "opacity:0;" in style + ";"
            or re.search(r"(^|\s)(sr-only|visually-hidden|screen-reader-text|d-none|hidden)(\s|$)", attrs.get("class") or ""))


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []          # [tag, oculto, cromo]
        self.buffers = []        # [tag, partes, cromo, attrs]
        self.meta = {}
        self.links = []
        self.anchors = []
        self.images = []
        self.headings = []
        self.items = []
        self.paragraphs = []
        self.ld = []
        self.styles = []
        self.title = ""
        self.text = []
        self._ld = None
        self._style = None

    def _hidden(self):
        return any(entry[1] for entry in self.stack)

    def _chrome(self):
        return any(entry[2] for entry in self.stack)

    def handle_starttag(self, tag, attrs_list):
        attrs = {k.lower(): (v or "") for k, v in attrs_list}
        if "style" in attrs:
            self.styles.append(attrs["style"])
        if tag == "script" and "ld+json" in (attrs.get("type") or "").lower():
            self._ld = []
        if tag == "style":
            self._style = []
        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").lower()
            if key and "content" in attrs and key not in self.meta:
                self.meta[key] = attrs["content"]
            return
        if tag == "link":
            rel = (attrs.get("rel") or "").lower()
            if "icon" in rel and attrs.get("href"):
                self.links.append((rel, attrs["href"], attrs.get("sizes") or ""))
            return
        if tag in VOID:
            if tag == "img" and not self._hidden() and not hidden(attrs):
                self.images.append({"src": attrs.get("src") or attrs.get("data-src") or "", "alt": attrs.get("alt") or "",
                                    "hint": " ".join([attrs.get("class") or "", attrs.get("id") or "", attrs.get("src") or ""]),
                                    "chrome": self._chrome()})
            return
        is_hidden = tag in SKIP or bool(hidden(attrs))
        self.stack.append([tag, is_hidden, tag in CHROME or bool(re.search(r"\b(nav|menu|footer|cookie)", attrs.get("class") or "", re.I))])
        if tag in CAPTURE and not self._hidden():
            self.buffers.append([tag, [], self._chrome(), attrs])

    def handle_endtag(self, tag):
        if tag == "script" and self._ld is not None:
            self.ld.append("".join(self._ld))
            self._ld = None
        if tag == "style" and self._style is not None:
            self.styles.append("".join(self._style))
            self._style = None
        if tag in VOID:
            return
        for index in range(len(self.buffers) - 1, -1, -1):
            if self.buffers[index][0] == tag:
                name, parts, chrome, attrs = self.buffers.pop(index)
                self._finish(name, clean("".join(parts), 400), chrome, attrs)
                break
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def _finish(self, tag, text, chrome, attrs):
        if tag == "a":
            self.anchors.append((attrs.get("href") or "", text))
        elif not text:
            return
        elif tag == "title":
            self.title = self.title or text
        elif tag in ("h1", "h2", "h3"):
            self.headings.append((tag, text, chrome))
        elif tag == "li" and not chrome:
            self.items.append(text)
        elif tag == "p" and not chrome:
            self.paragraphs.append(text)

    def handle_data(self, data):
        if self._ld is not None:
            self._ld.append(data)
            return
        if self._style is not None:
            self._style.append(data)
            return
        if self._hidden():
            return
        for buffer in self.buffers:
            buffer[1].append(data)
        if sum(len(t) for t in self.text) < MAX_TEXT:
            self.text.append(data)


def ld_nodes(raw_list):
    """Nodos de schema.org (JSON-LD). Datos estructurados que el propio comercio publica."""
    nodes = []

    def walk(value):
        if isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            nodes.append(value)
            for key in ("@graph", "mainEntity", "publisher", "provider"):
                if key in value:
                    walk(value[key])
    for raw in raw_list[:10]:
        try:
            walk(json.loads(raw))
        except ValueError:
            continue
    return nodes


def ld_types(node):
    value = node.get("@type") or []
    return [str(t).lower() for t in (value if isinstance(value, list) else [value])]


def business_node(nodes):
    best = None
    for node in nodes:
        types = ld_types(node)
        if any(t in SCHEMA_RUBROS or t in ("localbusiness", "organization", "store") for t in types):
            if best is None or any(t in SCHEMA_RUBROS for t in types):
                best = node
    return best or {}


def normalize_phone(raw):
    digits = re.sub(r"\D", "", raw or "")
    if raw and raw.strip().startswith("00"):
        digits = digits[2:]
    if not digits:
        return ""
    if raw.strip().startswith("+") or (digits.startswith("54") and len(digits) >= 12):
        return "+" + digits if 9 <= len(digits) <= 15 else ""
    if digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        return "+54" + digits
    return ""


def mobile(value):
    """En Argentina, WhatsApp usa el 9 después del 54."""
    return "+549" + value[3:] if value.startswith("+54") and len(value) == 13 else value


def pretty_phone(value):
    if value.startswith("+54") and len(value) in (13, 14):
        rest = value[3:]
        mobile = rest.startswith("9")
        rest = rest[1:] if mobile else rest
        area = 2 if rest.startswith("11") else (3 if len(rest) == 10 else 4)
        return "+54 " + ("9 " if mobile else "") + rest[:area] + " " + rest[area:-4] + "-" + rest[-4:]
    return value


def social(href):
    parts = urlsplit(href)
    host = re.sub(r"^(www|m|mobile)\.", "", (parts.hostname or "").lower())
    segs = [s for s in parts.path.split("/") if s]
    if not segs:
        return None
    if host == "instagram.com" and segs[0] not in ("p", "reel", "reels", "explore", "stories", "accounts", "share"):
        return "instagram", "https://www.instagram.com/" + segs[0] + "/"
    if host in ("facebook.com", "fb.com") and segs[0] not in ("sharer", "sharer.php", "share", "dialog", "plugins", "tr"):
        return "facebook", "https://www.facebook.com/" + "/".join(segs[:2] if segs[0] == "pages" else segs[:1])
    if host == "tiktok.com" and segs[0].startswith("@"):
        return "tiktok", "https://www.tiktok.com/" + segs[0]
    if host == "linkedin.com" and segs[0] in ("company", "in") and len(segs) > 1:
        return "linkedin", "https://www.linkedin.com/" + segs[0] + "/" + segs[1]
    return None


def whatsapp(href):
    parts = urlsplit(href)
    host = (parts.hostname or "").lower()
    number = ""
    if host in ("wa.me", "www.wa.me"):
        number = parts.path.strip("/").split("/")[0]
    elif host.endswith("whatsapp.com") or parts.scheme == "whatsapp":
        number = (parse_qs(parts.query).get("phone") or [""])[0]
    number = re.sub(r"\D", "", number)
    return "+" + number if 9 <= len(number) <= 15 else ""


def hex6(value):
    value = value.lower()
    return "#" + ("".join(c * 2 for c in value) if len(value) == 3 else value)


def colorful(hex_value):
    r, g, b = (int(hex_value[i:i + 2], 16) for i in (1, 3, 5))
    high, low = max(r, g, b), min(r, g, b)
    return high - low >= 40 and 40 <= high and low <= 235


def name_from_title(title):
    parts = [clean(p, 80) for p in re.split(r"\s+[|–—·•:-]\s+", title or "") if clean(p)]
    return parts[0] if parts else ""


def headline_split(text):
    """'Inicio - Panadería Lola' → 'Panadería Lola'. Evita que el nombre sea una palabra de navegación."""
    name = name_from_title(text)
    if GENERIC.match(name or ""):
        rest = [clean(p, 80) for p in re.split(r"\s+[|–—·•:-]\s+", text or "")][1:]
        name = rest[0] if rest else ""
    return name


class Profile:
    def __init__(self, origin, url=""):
        self.data = {"origen": origin, "url": url, "nombre": "", "descripcion": "", "telefono": "", "whatsapp": "",
                     "email": "", "direccion": "", "horario": "", "instagram": "", "facebook": "", "tiktok": "",
                     "linkedin": "", "logo": "", "imagen": "", "colores": [], "titulos": [], "servicios": [],
                     "texto_rubro": "", "fuentes": {}, "avisos": []}

    def set(self, field, value, source, limit=300):
        value = clean(value, limit)
        if value and not self.data.get(field):
            self.data[field] = value
            self.data["fuentes"][field] = source


def text_fields(profile, text, source):
    for match in EMAIL_RE.finditer(text):
        if not NOISE_EMAIL.search(match.group(0)):
            profile.set("email", match.group(0).rstrip("."), source, 160)
            break
    for match in PHONE_RE.finditer(text):
        phone = normalize_phone(match.group(0))
        if phone:
            profile.set("telefono", pretty_phone(phone), source, 40)
            break
    match = HOURS_RE.search(text)
    if match:
        profile.set("horario", match.group(0), source, 120)
    match = ADDRESS_RE.search(text)
    if match:
        profile.set("direccion", match.group(0), source, 160)
    for match in re.finditer(r"(?:instagram\.com/|(?<![\w@.])@)([A-Za-z0-9_.]{2,30})", text):
        handle = match.group(1).rstrip(".")
        if "." in handle and not re.search(r"instagram", match.group(0)):
            continue  # parece un email o dominio, no un usuario
        profile.set("instagram", "https://www.instagram.com/" + handle + "/", source)
        break


def from_html(html, url):
    parser = PageParser()
    try:
        parser.feed(html[:MAX_BYTES])
        parser.close()
    except Exception:  # HTML roto: nos quedamos con lo que se haya podido leer.
        pass
    profile = Profile("web", url)
    meta = parser.meta
    node = business_node(ld_nodes(parser.ld))
    types = ld_types(node)

    ld_name = node.get("name") if isinstance(node.get("name"), str) else ""
    profile.set("nombre", ld_name, "datos estructurados de la web (schema.org)", 80)
    profile.set("nombre", meta.get("og:site_name"), "web: nombre del sitio (og:site_name)", 80)
    profile.set("nombre", headline_split(parser.title), "web: título de la página", 80)
    profile.set("nombre", headline_split(meta.get("og:title")), "web: título para redes (og:title)", 80)
    h1 = next((t for tag, t, chrome in parser.headings if tag == "h1"), "")
    profile.set("nombre", h1, "web: título principal (h1)", 80)

    profile.set("descripcion", meta.get("description"), "web: descripción (meta description)")
    profile.set("descripcion", meta.get("og:description"), "web: descripción para redes (og:description)")
    profile.set("descripcion", node.get("description") if isinstance(node.get("description"), str) else "", "datos estructurados de la web (schema.org)")
    profile.set("descripcion", next((p for p in parser.paragraphs if len(p) >= 60), ""), "web: primer párrafo")

    for href, text in parser.anchors:
        href = href.strip()
        low = href.lower()
        if low.startswith("tel:"):
            phone = normalize_phone(href[4:])
            if phone:
                profile.set("telefono", pretty_phone(phone), "web: enlace de teléfono", 40)
        elif low.startswith("mailto:"):
            email = href[7:].split("?")[0]
            if EMAIL_RE.fullmatch(email) and not NOISE_EMAIL.search(email):
                profile.set("email", email, "web: enlace de email", 160)
        elif low.startswith(("http://", "https://", "whatsapp:")):
            number = whatsapp(href)
            if number:
                profile.set("whatsapp", pretty_phone(number), "web: botón de WhatsApp", 40)
                continue
            found = social(href)
            if found:
                profile.set(found[0], found[1], "web: enlace a redes")

    if isinstance(node.get("telephone"), str):
        phone = normalize_phone(node["telephone"])
        if phone:
            profile.set("telefono", pretty_phone(phone), "datos estructurados de la web (schema.org)", 40)
    if isinstance(node.get("email"), str):
        profile.set("email", node["email"].replace("mailto:", ""), "datos estructurados de la web (schema.org)", 160)
    address = node.get("address")
    if isinstance(address, dict):
        parts = [address.get(k) for k in ("streetAddress", "addressLocality") if isinstance(address.get(k), str)]
        profile.set("direccion", ", ".join(parts), "datos estructurados de la web (schema.org)", 160)
    elif isinstance(address, str):
        profile.set("direccion", address, "datos estructurados de la web (schema.org)", 160)
    hours = node.get("openingHours")
    if isinstance(hours, list):
        hours = ", ".join(h for h in hours if isinstance(h, str))
    if isinstance(hours, str):
        profile.set("horario", hours, "datos estructurados de la web (schema.org)", 120)
    for link in node.get("sameAs") or [] if isinstance(node.get("sameAs"), list) else []:
        found = social(str(link))
        if found:
            profile.set(found[0], found[1], "datos estructurados de la web (schema.org)")

    visible = clean(" ".join(parser.text), MAX_TEXT)
    text_fields(profile, visible, "web: texto de la página")

    def absolute(src):
        full = urljoin(url, src.strip()) if src else ""
        return full if full.startswith(("http://", "https://")) else ""

    logo = node.get("logo")
    if isinstance(logo, dict):
        logo = logo.get("url")
    profile.set("logo", absolute(logo) if isinstance(logo, str) else "", "datos estructurados de la web (schema.org)", 600)
    for image in parser.images:
        if re.search(r"logo", image["hint"] + " " + image["alt"], re.I) and absolute(image["src"]):
            profile.set("logo", absolute(image["src"]), "web: imagen marcada como logo", 600)
            break
    icons = sorted(parser.links, key=lambda l: ("apple-touch" not in l[0], -int((re.findall(r"\d+", l[2]) or ["0"])[0])))
    if icons:
        profile.set("logo", absolute(icons[0][1]), "web: ícono del sitio (aproximado)", 600)
    profile.set("imagen", absolute(meta.get("og:image") or ""), "web: imagen para redes (og:image)", 600)

    counts = {}
    theme = meta.get("theme-color") or meta.get("msapplication-tilecolor") or ""
    if re.fullmatch(r"#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3}", theme.strip()):
        counts[hex6(theme.strip()[1:])] = 1000
    for block in parser.styles[:200]:
        for match in HEX_RE.finditer(block[:50_000]):
            value = hex6(match.group(1))
            counts[value] = counts.get(value, 0) + 1
    colors = [c for c, _ in sorted(counts.items(), key=lambda kv: -kv[1]) if colorful(c)][:3]
    profile.data["colores"] = colors
    if colors:
        profile.data["fuentes"]["colores"] = "web: color de la barra del navegador y estilos" if theme else "web: colores más usados en los estilos"

    seen = set()
    titles = []
    for tag, text, chrome in parser.headings:
        key = text.lower()
        if tag in ("h1", "h2") and not chrome and 3 <= len(text) <= 120 and key not in seen and not GENERIC.match(text):
            seen.add(key)
            titles.append(clean(text, 120))
    profile.data["titulos"] = titles[:12]
    services = [t for tag, t, chrome in parser.headings if tag == "h3" and not chrome]
    if len(services) < 3:
        services = parser.items
    picked = []
    for text in services:
        key = text.lower()
        if 3 <= len(text) <= 60 and key not in seen and not GENERIC.match(text) and not re.search(r"https?://|@", text):
            seen.add(key)
            picked.append(clean(text, 60))
    profile.data["servicios"] = picked[:12]
    if picked:
        profile.data["fuentes"]["servicios"] = "web: subtítulos y listas de la página"
    if titles:
        profile.data["fuentes"]["titulos"] = "web: títulos de la página"

    rubro = [" ".join(SCHEMA_RUBROS.get(t, "") for t in types), profile.data["nombre"], profile.data["descripcion"],
             " ".join(titles), " ".join(picked), " ".join(parser.paragraphs[:8])]
    profile.data["texto_rubro"] = clean(" ".join(rubro), 4000)
    host = (urlsplit(url).hostname or "").lower()
    if host.endswith("instagram.com"):
        instagram_profile(profile, meta, url)
    elif host.endswith("facebook.com"):
        profile.data["facebook"] = profile.data["facebook"] or url
        profile.data["avisos"].append("Facebook muestra poco sin iniciar sesión. Si falta información, pegá el texto de la página.")
    if not profile.data["nombre"]:
        profile.data["avisos"].append("No encontramos el nombre del comercio: escribilo vos.")
    return profile.data


def instagram_profile(profile, meta, url):
    data = profile.data
    data["instagram"] = "https://www.instagram.com/" + ([s for s in urlsplit(url).path.split("/") if s] or [""])[0] + "/"
    data["fuentes"]["instagram"] = "dirección que pegaste"
    title = meta.get("og:title") or ""
    name = re.split(r"\s*\(@|\s*•", title)[0].strip()
    if name and not name.lower().startswith("instagram"):
        data["nombre"] = clean(name, 80)
        data["fuentes"]["nombre"] = "Instagram: nombre del perfil"
    description = meta.get("og:description") or meta.get("description") or ""
    # Seguidores y publicaciones no se usan: son cifras que cambian y no van en una demo.
    bio = re.sub(r"^[\d.,\s]+[KkMm]?\s*(Followers|seguidores).*?-\s*", "", description)
    bio = re.sub(r"(See Instagram photos and videos from|Mirá las fotos y videos de).*$", "", bio).strip(" -\"“”")
    data["descripcion"] = clean(bio) if bio and bio != description else ""
    data["fuentes"].pop("descripcion", None)
    if data["descripcion"]:
        data["fuentes"]["descripcion"] = "Instagram: biografía"
    data["texto_rubro"] = clean(data["nombre"] + " " + data["descripcion"], 4000)
    data["telefono"] = data["email"] = ""
    data["avisos"].append("Instagram no deja leer el perfil completo sin iniciar sesión. Pegá la biografía y los datos de contacto en «Texto» para completar.")


def from_text(text):
    text = str(text or "")[:MAX_TEXT]
    profile = Profile("texto")
    source = "texto que pegaste"
    lines = [clean(line, 200) for line in text.splitlines() if clean(line)]
    profile.set("nombre", next((l for l in lines if len(l) <= 80 and not EMAIL_RE.search(l) and not PHONE_RE.search(l)), ""), source + " (primera línea)", 80)
    profile.set("descripcion", next((l for l in lines if len(l) >= 40), ""), source)
    for match in re.finditer(r"https?://\S+|(?:wa\.me|instagram\.com|facebook\.com|tiktok\.com)/\S+", text):
        href = match.group(0).rstrip(".,)")
        if not href.startswith("http"):
            href = "https://" + href
        number = whatsapp(href)
        if number:
            profile.set("whatsapp", pretty_phone(number), source, 40)
            continue
        found = social(href)
        if found:
            profile.set(found[0], found[1], source)
    match = re.search(r"whats?app[^\d+]{0,15}([+\d][\d\s().-]{8,20})", text, re.I)
    if match and normalize_phone(match.group(1)):
        profile.set("whatsapp", pretty_phone(mobile(normalize_phone(match.group(1)))), source, 40)
    text_fields(profile, text, source)
    bullets = [clean(re.sub(r"^\s*[-•*·✓✔►▸➤→]+\s*", "", l), 60) for l in text.splitlines() if re.match(r"^\s*[-•*·✓✔►▸➤→]", l)]
    profile.data["servicios"] = [b for b in bullets if 3 <= len(b) <= 60][:12]
    if profile.data["servicios"]:
        profile.data["fuentes"]["servicios"] = source + " (viñetas)"
    profile.data["texto_rubro"] = clean(text, 4000)
    if not profile.data["nombre"]:
        profile.data["avisos"].append("No encontramos el nombre del comercio: escribilo vos.")
    return profile.data


def read(s, payload):
    """POST /api/demo/leer {url} o {texto}: devuelve el perfil del comercio. No guarda nada."""
    if not isinstance(payload, dict):
        raise s.ApiError(400, "Pedido incorrecto.")
    texto = str(payload.get("texto") or "").strip()
    url = str(payload.get("url") or "").strip()
    if texto and not url:
        return from_text(texto)
    if not url:
        raise s.ApiError(400, "Pegá la web o el Instagram del comercio, o un texto con sus datos.")
    try:
        final, ctype, body = fetch(url)
    except FetchError as err:
        raise s.ApiError(400, str(err))
    content = decode(body, ctype)
    if ctype.startswith("text/plain"):
        data = from_text(content)
        data["origen"], data["url"] = "web", final
        return data
    data = from_html(content, final)
    if texto:  # Lo pegado completa lo que la web no mostró (por ejemplo, la biografía de Instagram).
        extra = from_text(texto)
        for key, value in extra.items():
            if key in ("origen", "url", "fuentes", "avisos"):
                continue
            if value and not data.get(key):
                data[key] = value
                if key in extra["fuentes"]:
                    data["fuentes"][key] = extra["fuentes"][key]
        data["texto_rubro"] = clean(data["texto_rubro"] + " " + extra["texto_rubro"], 4000)
    return data


# --- Alta del cliente demo -----------------------------------------------------------

def logo_data(url):
    """Baja el logo (con las mismas protecciones) y lo devuelve como data URL. Si falla, no hay logo."""
    try:
        _, ctype, body = fetch(url, accept=tuple(IMAGE_TYPES), limit=MAX_IMAGE)
    except FetchError:
        return ""
    ctype = ctype.split(";")[0].strip().lower()
    if ctype not in IMAGE_TYPES or len(body) >= MAX_IMAGE:
        return ""
    return "data:%s;base64,%s" % (ctype, base64.b64encode(body).decode())


def create_client(s, payload):
    """POST /api/demo/armar: crea el cliente demo con los datos confirmados. Lo que no pasa la validación
    de Clientes queda en las notas para completarlo a mano. La landing se arma en el constructor."""
    if not isinstance(payload, dict):
        raise s.ApiError(400, "Pedido incorrecto.")
    get = lambda key, limit=300: clean(payload.get(key), limit)
    nombre = get("nombre", 100)
    if not nombre:
        raise s.ApiError(400, "Escribí el nombre del comercio.")
    leftovers = []
    phone = normalize_phone(get("telefono", 40)) or normalize_phone(get("whatsapp", 40))
    if (get("telefono") or get("whatsapp")) and not phone:
        leftovers.append("Teléfono: " + (get("telefono") or get("whatsapp")))
    email = get("email", 160)
    if email and not s.EMAIL_RE.fullmatch(email):
        leftovers.append("Email: " + email)
        email = ""
    site = s.legal_url(get("url", 600))
    hours = get("horario", 200)
    if hours and not s.valid_business_hours(hours):
        leftovers.append("Horario: " + hours)
        hours = ""
    colors = [c for c in payload.get("colores") or [] if isinstance(c, str) and s.COLOR_RE.match(c)]
    origen = "la web " + site if site else "un texto pegado"
    notes = ["Demo armada desde %s el %s, sin IA. Revisá los datos y los textos sugeridos antes de mostrarla."
             % (origen, date.today().strftime("%d/%m/%Y"))] + leftovers
    if get("whatsapp") and normalize_phone(get("whatsapp")) != phone:
        notes.append("WhatsApp: " + get("whatsapp"))
    values = {"nombre": nombre, "rubro": get("rubro", 100), "email": email, "telefono": phone, "sitio": site,
              "direccion": get("direccion", 160), "horario": hours, "instagram": get("instagram"),
              "facebook": get("facebook"), "linkedin": get("linkedin"), "notas": "\n".join(notes),
              "tipo_cliente": "demo"}
    if colors:
        values["color_primario"] = colors[0]
    if len(colors) > 1:
        values["color_secundario"] = colors[1]
    logo = get("logo", 600)
    if logo and payload.get("usar_logo"):
        values["logo_data"] = logo_data(logo)
        if values["logo_data"]:
            values["logo_modo"] = "imagen-texto"
        else:
            values.pop("logo_data")
    # Si ya hay una demo con ese nombre, se usa esa (evita clientes repetidos al reintentar).
    existing = next((c for c in s.read_data("clientes", []) if s.client_type(c) == "demo"
                     and c.get("nombre", "").casefold() == nombre.casefold()), None)
    if existing:
        client = s.get_client(existing["id"])
        link_prospect(s, payload.get("prospecto_id"), client, nombre)
        return client
    try:
        client = s.create_client(values)
    except s.ApiError:
        if "logo_data" not in values:
            raise
        values.pop("logo_data")
        values.pop("logo_modo", None)
        client = s.create_client(values)
    link_prospect(s, payload.get("prospecto_id"), client, nombre)
    return client


def link_prospect(s, prospect, client, nombre):
    if isinstance(prospect, int) and prospect > 0:
        import prospects
        try:
            prospects.link_demo(s, prospect, client["id"], nombre)
        except s.ApiError:
            pass
