"""Pruebas de punta a punta de la API, en modo online (como en Vercel) con GitHub y Redis simulados.

    python3 scripts/test-api.py

Levanta el panel en un puerto libre con datos de prueba (tests/fixtures) y prueba lo que no se puede romper:
acceso, límites de intentos, guardados simultáneos, portal, pedidos con fotos, visitas, consultas y publicar.
"""
import base64
import hashlib
import io
import zipfile
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import servicios_simulados as sim  # noqa: E402

CREATIVE_IDS = ["hero-original","header-identidad","movimiento-intencional","mobile","movimiento-accesible","identidad-coherente","modulos-interiores"]

TEAM = {"usuario": "equipo", "clave": "clave-del-equipo-123"}
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Client:
    """Pedidos HTTP con cookies a mano: las cookies son Secure (como en Vercel) y acá se prueba por http."""

    def __init__(self, base, ip="10.0.0.1"):
        self.base, self.ip, self.cookies = base, ip, {}

    def call(self, method, path, body=None, raw=False, headers=None):
        h = {"Content-Type": "application/json", "X-Real-IP": self.ip}
        if self.cookies:
            h["Cookie"] = "; ".join("%s=%s" % kv for kv in self.cookies.items())
        h.update(headers or {})
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        opener = urllib.request.build_opener(NoRedirect())
        try:
            resp = opener.open(req, timeout=60)
            status, out, headers_out = resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as err:
            status, out, headers_out = err.code, err.read(), err.headers
        for c in headers_out.get_all("Set-Cookie") or []:
            k, _, v = c.split(";")[0].partition("=")
            if v:
                self.cookies[k] = v
            else:
                self.cookies.pop(k, None)
        if raw:
            return status, out
        try:
            return status, json.loads(out or b"null")
        except ValueError:
            return status, out

    def login(self, usuario=TEAM["usuario"], clave=TEAM["clave"]):
        return self.call("POST", "/api/login", {"usuario": usuario, "clave": clave})[0]


def read_js(repo, path):
    text = sim.repo_file(repo, path).decode("utf-8")
    return json.loads(text[text.index("=") + 1:text.rindex(";")])


ARMADO = {}


def armado_url():
    """Levanta una vez la función de armado en Node (api/armar.mjs) para las pruebas de Publicar."""
    if "url" not in ARMADO:
        ARMADO["url"] = None
        node = shutil.which("node")
        if node and (ROOT / "node_modules" / "jsdom").is_dir():
            port = free_port()
            env = dict(os.environ, LANZATE_SECRETO="secreto-de-prueba-0123456789abcdefghij")
            proc = subprocess.Popen([node, str(ROOT / "scripts" / "servidor-armado.mjs"), str(port)], cwd=str(ROOT),
                                    env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            if proc.stdout.readline().strip() == b"listo":
                ARMADO["url"], ARMADO["proc"] = "http://127.0.0.1:%d" % port, proc
    return ARMADO["url"]


class ApiTest(unittest.TestCase):
    EXTRA_ENV = {}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        datos = Path(cls.tmp, "datos")
        shutil.copytree(ROOT / "tests" / "fixtures" / "datos", datos)
        sim.load("repositorio-modulos", str(ROOT))
        sim.load("lanzate-datos", str(datos))
        sim.load("lanzate", str(ROOT / "tests" / "fixtures" / "sitio"))
        github, redis = sim.start()
        port = free_port()
        env = dict(os.environ, VERCEL="1", GITHUB_TOKEN="token-de-prueba", LANZATE_GITHUB_API=github,
                   LANZATE_REPO="prueba/repositorio-modulos", LANZATE_SITIO_REPO="prueba/lanzate",
                   LANZATE_DATOS_REPO="prueba/lanzate-datos", KV_REST_API_URL=redis, KV_REST_API_TOKEN="x",
                   LANZATE_USUARIO=TEAM["usuario"], LANZATE_CLAVE=TEAM["clave"],
                   LANZATE_SECRETO="secreto-de-prueba-0123456789abcdefghij", HOME=cls.tmp)
        env.pop("LANZATE_ARMADO", None)
        if armado_url():
            env["LANZATE_ARMADO_URL"] = armado_url()
        env.update(cls.EXTRA_ENV)
        # The server logs every request to stderr. A pipe nobody reads fills up after a few
        # hundred requests and freezes the server (the browser QA hung on its third engine).
        cls.server_log = open(Path(cls.tmp, "server-stderr.log"), "wb")
        cls.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py"), str(port)], cwd=str(ROOT), env=env,
                                    stdout=subprocess.DEVNULL, stderr=cls.server_log)
        cls.base = "http://127.0.0.1:%d" % port
        for _ in range(100):
            try:
                urllib.request.urlopen(cls.base + "/api/sesion", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        cls.team = Client(cls.base, "10.0.0.1")
        assert cls.team.login() == 200, "no se pudo entrar con la clave del equipo"
        cls.client_id = read_js("lanzate-datos", "data/clientes.js")[0]["id"]
        cls.slug = read_js("lanzate-datos", "data/clientes.js")[0]["slug"]
        cls.landing = read_js("lanzate-datos", "data/landings.js")[0]

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(10)
        cls.server_log.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        sim.reset_redis()

    # --- Acceso ---------------------------------------------------------------------------
    def test_import_brief_requires_auth_and_configured_bridge(self):
        endpoint = "/api/clientes/brief"
        before = sim.repo_file("lanzate-datos", "data/clientes.js")
        self.assertEqual(Client(self.base, "10.0.8.6").call("POST", endpoint, {"id": "mal"} )[0], 401)
        self.assertEqual(self.team.call("POST", endpoint, {"id": "mal"})[0], 400)
        self.assertEqual(self.team.call("POST", endpoint, {"id": "00000000-0000-4000-8000-000000000001"})[0], 503)
        self.assertEqual(before, sim.repo_file("lanzate-datos", "data/clientes.js"))

    def test_private_data_needs_team_session(self):
        anon = Client(self.base, "10.1.0.1")
        self.assertEqual(anon.call("GET", "/api/clientes")[0], 401)
        self.assertEqual(anon.call("GET", "/data/clientes.js", raw=True)[0], 401)
        self.assertEqual(anon.call("GET", "/data/landings.js", raw=True)[0], 401)
        self.assertEqual(anon.call("GET", "/maquetas/clientes.html", raw=True)[0], 303)
        self.assertEqual(self.team.call("GET", "/data/clientes.js", raw=True)[0], 200)

    def test_csp_on_panel_and_portal(self):
        req = urllib.request.Request(self.base + "/portal/%s/" % self.slug)
        with urllib.request.urlopen(req) as resp:
            self.assertIn("frame-ancestors 'self'", resp.headers.get("Content-Security-Policy", ""))

    def test_login_lockout_is_per_user_and_connection(self):
        attacker = Client(self.base, "10.2.0.1")
        codes = [attacker.login(clave="mala") for _ in range(6)]
        self.assertEqual(codes[:5], [401] * 5)
        self.assertEqual(codes[5], 429, "al 6.º intento desde la misma conexión tiene que bloquear")
        owner = Client(self.base, "10.2.0.2")
        self.assertEqual(owner.login(), 200, "el dueño, desde otra conexión, tiene que poder entrar")

    def test_login_limit_per_connection(self):
        bot = Client(self.base, "10.3.0.1")
        codes = [bot.call("POST", "/api/portal/login", {"usuario": "u%d" % n, "clave": "x"})[0] for n in range(21)]
        self.assertEqual(codes[-1], 429)

    # --- Guardados ------------------------------------------------------------------------
    def test_simultaneous_saves_are_all_kept(self):
        ids = []
        for n in range(4):
            status, out = self.team.call("POST", "/api/clientes", {"nombre": "Simultáneo %d" % n})
            self.assertEqual(status, 200, out)
            ids.append(out["id"])
        rows = {i: self.team.call("GET", "/api/clientes/%d" % i)[1] for i in ids}
        results = {}

        def save(i):
            body = dict(rows[i], notas="nota-%d" % i)
            results[i] = self.team.call("PUT", "/api/clientes/%d" % i, body)[0]
        threads = [threading.Thread(target=save, args=(i,)) for i in ids]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(sorted(results.values()), [200] * 4)
        saved = {c["id"]: c.get("notas") for c in read_js("lanzate-datos", "data/clientes.js")}
        for i in ids:
            self.assertEqual(saved[i], "nota-%d" % i, "se perdió el guardado del cliente %d" % i)
        for i in ids:
            self.team.call("DELETE", "/api/clientes/%d" % i)

    def test_private_data_never_written_to_public_repo(self):
        self.team.call("POST", "/api/clientes", {"nombre": "Solo privado"})
        for path in ("data/clientes.js", "data/landings.js"):
            self.assertIsNone(sim.repo_file("repositorio-modulos", path))
            self.assertIsNotNone(sim.repo_file("lanzate-datos", path))

    def test_basic_modules_do_not_consume_plan_quota(self):
        # Load server functions without starting HTTP listener.
        import sys
        sys.path.insert(0, str(ROOT))
        import server
        items = [{"id": name + "-1"} for name in (
            "navegacion", "whatsapp", "donde-nos-encontramos", "footer",
            "hero-full-imagen", "servicios", "productos", "beneficios")]
        self.assertEqual(len(server.content_sections(items)), 4)

    def test_advanced_tracking_requires_pro(self):
        import sys
        sys.path.insert(0, str(ROOT))
        import server
        codes = {"ga4": "G-AB12CD34EF", "gtm": "", "meta_pixel": ""}
        row = {"plan_id": "express", "plan_condiciones": {"id": "express"}, "medicion": codes}
        self.assertFalse(server.advanced_tracking(row, {})["incluida"])
        self.assertEqual(server.advanced_tracking(row, {})["ga4"], "")
        row.update(plan_id="pro", plan_condiciones={"id": "pro"})
        self.assertTrue(server.advanced_tracking(row, {})["incluida"])
        self.assertEqual(server.advanced_tracking(row, {})["ga4"], codes["ga4"])
        self.assertEqual(server.advanced_tracking({"plan_id": "pro", "plan_condiciones": {"id": "pro"}}, codes)["ga4"], "")

    # --- Portal ---------------------------------------------------------------------------
    def portal_access(self, usuario="prueba-portal"):
        status, out = self.team.call("POST", "/api/clientes/%d/acceso" % self.client_id, {"usuario": usuario, "clave": ""})
        self.assertEqual(status, 200, out)
        return out["clave_nueva"]

    def test_portal_password_is_hash_only_and_not_retrievable(self):
        clave = self.portal_access()
        self.assertGreaterEqual(len(clave), 8)
        row = next(c for c in read_js("lanzate-datos", "data/clientes.js") if c["id"] == self.client_id)
        self.assertNotIn("clave", row["portal"], "no guardar copia recuperable")
        self.assertTrue(row["portal"]["hash"].startswith("scrypt$"))
        self.assertNotIn(clave, sim.repo_file("lanzate-datos", "data/clientes.js").decode("utf-8"), "se guarda cifrada")
        self.assertEqual(self.team.call("GET", "/api/clientes/%d" % self.client_id)[1].get("portal_clave"), "")
        status, out = self.team.call("POST", "/api/clientes/%d/acceso" % self.client_id, {"usuario": "prueba-portal", "clave": "una-clave-elegida"})
        self.assertEqual(status, 200, out)
        self.assertEqual(self.team.call("GET", "/api/clientes/%d" % self.client_id)[1].get("portal_clave"), "")
        portal = Client(self.base, "10.4.0.1")
        status, _ = portal.call("POST", "/api/portal/login", {"usuario": "prueba-portal", "clave": "una-clave-elegida", "sitio": self.slug})
        self.assertEqual(status, 200)

    def test_portal_request_with_photo_is_private(self):
        clave = self.portal_access("pedido-portal")
        portal = Client(self.base, "10.5.0.1")
        portal.call("POST", "/api/portal/login", {"usuario": "pedido-portal", "clave": clave, "sitio": self.slug})
        foto = "data:image/png;base64," + base64.b64encode(PNG).decode()
        status, out = portal.call("POST", "/api/portal/pedidos?sitio=" + self.slug, {
            "landing": self.landing["slug"], "nota": "Cambiar la foto de portada",
            "cambios": [{"tipo": "imagen", "seccion": "Portada", "antes": "", "despues": "", "detalle": "foto nueva"}],
            "fotos": [{"data": foto, "cambio": 0, "nota": "Portada"}]})
        self.assertEqual(status, 200, out)
        row = next(c for c in read_js("lanzate-datos", "data/clientes.js") if c["id"] == self.client_id)
        fotos = [f for p in row.get("pedidos", []) for f in (p.get("fotos") or [])]
        self.assertTrue(fotos, "el pedido tiene que guardar la foto")
        path = fotos[-1] if isinstance(fotos[-1], str) else fotos[-1].get("ruta") or fotos[-1].get("src")
        self.assertTrue(path.startswith("/pedidos/"), path)
        self.assertIsNotNone(sim.repo_file("lanzate-datos", path.lstrip("/")))
        self.assertIsNone(sim.repo_file("repositorio-modulos", path.lstrip("/")))
        self.assertEqual(Client(self.base, "10.5.0.9").call("GET", path, raw=True)[0], 404)
        self.assertEqual(portal.call("GET", path, raw=True)[0], 200)
        self.assertEqual(self.team.call("GET", path, raw=True)[0], 200)

    def test_review_before_after_is_private_and_does_not_publish(self):
        """El original y la propuesta son dos lecturas; ningún dato publicado cambia."""
        clave = self.portal_access("comparador-portal")
        portal = Client(self.base, "10.5.0.22")
        status, _ = portal.call("POST", "/api/portal/login", {
            "usuario": "comparador-portal", "clave": clave, "sitio": self.slug})
        self.assertEqual(status, 200)
        before = sim.repo_file("lanzate-datos", "data/landings.js")
        status, result = portal.call("POST", "/api/portal/pedidos?sitio=" + self.slug, {
            "landing": self.landing["slug"],
            "cambios": [{"tipo": "texto", "seccion": "Propiedades",
                         "antes": "Propiedades destacadas",
                         "despues": "Propiedades para vos"}]})
        self.assertEqual(status, 200, result)
        path = "/api/clientes/%d/pedidos/%s/vista" % (self.client_id, result["id"])
        self.assertEqual(Client(self.base, "10.5.0.23").call("GET", path, raw=True)[0], 401)
        original_status, original = self.team.call("GET", path + "?vista=original", raw=True)
        proposal_status, proposal = self.team.call("GET", path, raw=True)
        self.assertEqual((original_status, proposal_status), (200, 200))
        self.assertIn(b"Propiedades destacadas", original)
        self.assertNotIn(b"Propiedades para vos", original)
        self.assertIn(b"Propiedades para vos", proposal)
        self.assertIn(b"data-lz-cambio", proposal)
        self.assertEqual(before, sim.repo_file("lanzate-datos", "data/landings.js"),
                         "Mirar las propuestas no debe modificar la landing")

    def test_forgot_password_is_limited(self):
        bot = Client(self.base, "10.6.0.1")
        codes = [bot.call("POST", "/api/portal/olvide", {"usuario": "nadie"})[0] for _ in range(11)]
        self.assertEqual(codes[:10], [200] * 10)
        self.assertEqual(codes[10], 429)

    # --- Visitas y consultas --------------------------------------------------------------
    def test_visits_count_once_per_connection_and_day(self):
        bot = Client(self.base, "10.7.0.1")
        for _ in range(20):
            bot.call("POST", "/api/visita", {"l": self.landing["id"], "r": ""}, headers={"User-Agent": "Mozilla/5.0"})
        Client(self.base, "10.7.0.2").call("POST", "/api/visita", {"l": self.landing["id"], "r": ""}, headers={"User-Agent": "Mozilla/5.0"})
        stats = sim.STORE.get("lz:v:%d" % self.landing["id"]) or {}
        self.assertEqual(sum(int(v) for v in stats.values()), 2)

    def test_leads_are_limited_per_connection(self):
        bot = Client(self.base, "10.8.0.1")
        codes = [bot.call("POST", "/api/consultas/nueva", {"l": self.landing["id"], "datos": {"mensaje": "spam %d" % n}})[0]
                 for n in range(7)]
        self.assertEqual(codes[:5], [200] * 5)
        self.assertEqual(codes[5:], [429, 429])

    # --- Logo SVG y publicar --------------------------------------------------------------
    def test_svg_logo_is_cleaned(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><script>alert(2)</script><circle r="4"/></svg>'
        status, out = self.team.call("POST", "/api/clientes", {
            "nombre": "Logo SVG", "logo_data": "data:image/svg+xml;base64," + base64.b64encode(svg).decode()})
        self.assertEqual(status, 200, out)
        stored = sim.repo_file("repositorio-modulos", "l/logo-svg/logo.svg")
        self.assertIsNotNone(stored)
        self.assertNotIn(b"alert", stored)
        self.assertIn(b"circle", stored)
        self.team.call("DELETE", "/api/clientes/%d" % out["id"])

    # --- Mejoras de la auditoría ---------------------------------------------------------
    def test_landing_preview_has_no_third_party_scripts(self):
        """Dentro del panel la landing no lleva medición ni registra visitas, y tiene la política del panel."""
        path = "/l/%s/%s/" % (self.slug, self.landing["slug"])
        with urllib.request.urlopen(urllib.request.Request(self.base + path)) as resp:
            body = resp.read().decode("utf-8")
            self.assertIn("connect-src 'self'", resp.headers.get("Content-Security-Policy", ""))
        self.assertNotIn('name="lz-api"', body)
        self.assertNotIn("googletagmanager.com/gtm.js", body)

    def test_requests_out_of_plan_are_marked_and_paused_accounts_blocked(self):
        planes = self.team.call("GET", "/api/planes")[1]
        self.assertTrue(planes, "las pruebas necesitan al menos un plan")
        clave = self.portal_access("plan-portal")
        portal = Client(self.base, "10.9.0.1")
        self.assertEqual(portal.call("POST", "/api/portal/login", {"usuario": "plan-portal", "clave": clave, "sitio": self.slug})[0], 200)
        try:
            self.assertEqual(self.team.call("PUT", "/api/clientes/%d/plan" % self.client_id,
                                            {"plan": planes[0]["id"], "plan_vence": "2020-01-01"})[0], 200)
            status, out = portal.call("POST", "/api/portal/pedidos?sitio=" + self.slug, {"nota": "Pedido con el plan vencido"})
            self.assertEqual(status, 200, out)
            row = next(c for c in read_js("lanzate-datos", "data/clientes.js") if c["id"] == self.client_id)
            pedido = next(p for p in row["pedidos"] if p["id"] == out["id"])
            self.assertEqual(pedido.get("fuera_de_plan"), "plan vencido")
            ficha = self.team.call("GET", "/api/clientes/%d" % self.client_id)[1]
            self.assertEqual(self.team.call("PUT", "/api/clientes/%d" % self.client_id, dict(ficha, estado="pausado"))[0], 200)
            status, out = portal.call("POST", "/api/portal/pedidos?sitio=" + self.slug, {"nota": "Pedido con la cuenta pausada"})
            self.assertEqual(status, 403, out)
        finally:
            ficha = self.team.call("GET", "/api/clientes/%d" % self.client_id)[1]
            self.team.call("PUT", "/api/clientes/%d" % self.client_id, dict(ficha, estado="activo"))
            self.team.call("PUT", "/api/clientes/%d/plan" % self.client_id, {"plan": "", "plan_vence": ""})

    def test_bad_input_gets_a_json_error_instead_of_a_cut_connection(self):
        status, out = self.team.call("DELETE", "/api/clientes/%d/pedidos?fecha=abc" % self.client_id)
        self.assertEqual(status, 400, out)
        self.assertIn("error", out)

    def test_ficha_360_sin_informacion_sensible_y_sin_pagos_inventados(self):
        """Caso aislado para no alterar el cliente que usan otros tests del backoffice."""
        status, created = self.team.call("POST", "/api/clientes", {"nombre": "Ficha 360 pruebas"})
        self.assertEqual(status, 200, created)
        cid = created["id"]
        try:
            status, result = self.team.call("GET", "/api/gestion/clientes/%d" % cid)
            self.assertEqual(status, 200, result)
            self.assertIn("cliente", result)
            self.assertIn("actividad", result)
            self.assertIn("alertas", result)
            self.assertIn("solicitudes", result)
            self.assertIn("resumen_360", result)
            self.assertNotIn("portal", result["cliente"])
            self.assertNotIn("portal_clave", result["cliente"])
            self.assertNotIn("portal_usuario", result["cliente"])
            self.assertEqual(result["resumen_360"]["pagos_pendientes"], 0)
            self.assertEqual(result["resumen_360"]["saldos_pendientes"], {"ARS": 0, "USD": 0})
            self.assertEqual(result["resumen_360"]["landings"], 0)
            self.assertTrue(any(event["tipo"] == "cliente" for event in result["actividad"]))
            status, updated = self.team.call("POST", "/api/gestion/clientes/%d/movimientos" % cid, {
                "revision": result["revision"], "concepto": "Cuota registrada",
                "importe_centavos": 1200000, "moneda": "ARS", "estado": "pendiente",
                "vencimiento": "2026-11-24"})
            self.assertEqual(status, 200, updated)
            self.assertEqual(updated["resumen_360"]["pagos_pendientes"], 1)
            self.assertEqual(updated["resumen_360"]["saldos_pendientes"]["ARS"], 1200000)
            self.assertTrue(any(event["tipo"] == "pago" for event in updated["actividad"]))
        finally:
            self.team.call("DELETE", "/api/clientes/%d" % cid)

    def test_demo_excluded_from_commercial_operations(self):
        status, demo = self.team.call("POST", "/api/clientes", {"nombre": "Demo QA aislada", "tipo_cliente": "demo"})
        self.assertEqual(status, 200, demo)
        cid = demo["id"]
        route = "/api/gestion/clientes/%d" % cid
        try:
            status, dashboard = self.team.call("GET", "/api/gestion/clientes")
            self.assertEqual(status, 200, dashboard)
            self.assertNotIn(cid, [c["id"] for c in dashboard["clientes"]])
            for method, url, payload in (("GET", route, None), ("PUT", route, {}),
                                         ("POST", route + "/movimientos", {})):
                self.assertEqual(self.team.call(method, url, payload)[0], 400)
        finally:
            self.team.call("DELETE", "/api/clientes/%d" % cid)

    def test_propuesta_comercial_personalizada(self):
        status, real = self.team.call("POST", "/api/clientes", {"nombre": "Propuesta QA", "tipo_cliente": "real"})
        self.assertEqual(status, 200, real)
        cid = real["id"]
        url = "/api/clientes/%d/propuestas-comerciales" % cid
        try:
            self.assertEqual(Client(self.base, "10.2.8.6").call("GET", url)[0], 401)
            self.assertEqual(self.team.call("GET", url)[1], {"revision": 0, "propuestas": []})
            self.assertEqual(self.team.call("POST", url, {"revision": 0, "titulo": "Inválida", "inicial_centavos": -1})[0], 400)
            status, draft = self.team.call("POST", url, {"revision": 0, "titulo": "Web a medida"})
            self.assertEqual(status, 200, draft)
            prop = draft["propuestas"][0]
            self.assertIsNone(prop["inicial_centavos"])
            self.assertIsNone(prop["mensual_centavos"])
            self.assertEqual(self.team.call("POST", url, {"revision": draft["revision"], "titulo": "Otro"})[0], 409)
            transition = {"revision": draft["revision"], "id": prop["id"], "accion": "enviada", "confirmado": True}
            self.assertEqual(self.team.call("PUT", url, transition)[0], 400)
            body = {"revision": draft["revision"], "id": prop["id"], "accion": "guardar",
                    "titulo": "Web a medida", "alcance": "Header y hero originales, publicación",
                    "mantenimiento": "Alojamiento y soporte", "condiciones": "50/50 y abono mensual",
                    "moneda": "ARS", "inicial_centavos": 1000000, "mensual_centavos": 200000}
            self.assertEqual(self.team.call("PUT", url, dict(body, revision=0))[0], 409)
            status, saved = self.team.call("PUT", url, body)
            self.assertEqual(status, 200, saved)
            transition["revision"] = saved["revision"]
            self.assertEqual(self.team.call("PUT", url, dict(transition, confirmado=False))[0], 400)
            status, sent = self.team.call("PUT", url, transition)
            self.assertEqual(status, 200, sent)
            self.assertEqual(sent["propuestas"][0]["estado"], "enviada")
            self.assertEqual(self.team.call("PUT", url, dict(body, revision=sent["revision"]))[0], 409)
            status, accepted = self.team.call("PUT", url, dict(transition, revision=sent["revision"], accion="aceptada"))
            self.assertEqual(status, 200, accepted)
            self.assertEqual(accepted["propuestas"][0]["estado"], "aceptada")
            self.assertEqual(accepted["propuestas"][0]["mensual_centavos"], 200000)
            self.assertIsNotNone(sim.repo_file("lanzate-datos", "propuestas-comerciales/%d.json" % cid))
            self.assertIsNone(sim.repo_file("repositorio-modulos", "propuestas-comerciales/%d.json" % cid))
            self.assertEqual(self.team.call("GET", "/api/gestion/clientes/%d" % cid)[1]["movimientos"], [])
        finally:
            self.team.call("DELETE", "/api/clientes/%d" % cid)
        self.assertIsNone(sim.repo_file("lanzate-datos", "propuestas-comerciales/%d.json" % cid))

    def test_gestion_clientes_pagos_y_seguimiento(self):
        """La cartera parte sin cobros inventados, preserva ARS/USD y aísla datos privados."""
        status, real = self.team.call("POST", "/api/clientes", {"nombre": "QA cartera real", "tipo_cliente": "real"})
        self.assertEqual(status, 200, real)
        cid = real["id"]
        try:
            status, dashboard = self.team.call("GET", "/api/gestion/clientes")
            self.assertEqual(status, 200, dashboard)
            summary = next(c for c in dashboard["clientes"] if c["id"] == cid)
            self.assertFalse(summary["tiene_registro_cobros"])
            self.assertEqual(summary["pagos_pendientes"], 0)
            status, detail = self.team.call("GET", "/api/gestion/clientes/%d" % cid)
            self.assertEqual(status, 200, detail)
            self.assertEqual(detail["inicio"], "")
            status, saved = self.team.call("PUT", "/api/gestion/clientes/%d" % cid, {
                "inicio": "2026-11-01", "proximo_contacto": "2026-12-01",
                "notas": "Revisar dominio registrado", "revision": detail["revision"]})
            self.assertEqual(status, 200, saved)
            self.assertEqual(saved["inicio"], "2026-11-01")
            status, movement = self.team.call("POST", "/api/gestion/clientes/%d/movimientos" % cid, {
                "revision": saved["revision"], "concepto": "Abono noviembre",
                "importe_centavos": 1990000, "moneda": "ARS", "estado": "pendiente",
                "vencimiento": "2026-11-05"})
            self.assertEqual(status, 200, movement)
            self.assertEqual(movement["movimientos"][-1]["importe_centavos"], 1990000)
            status, duplicate = self.team.call("POST", "/api/gestion/clientes/%d/movimientos" % cid, {
                "revision": saved["revision"], "concepto": "Duplicado",
                "importe_centavos": 100, "moneda": "USD", "estado": "pendiente", "vencimiento": "2026-12-05"})
            self.assertEqual(status, 409, duplicate)
            status, refreshed = self.team.call("GET", "/api/gestion/clientes")
            item = next(c for c in refreshed["clientes"] if c["id"] == cid)
            self.assertTrue(item["tiene_registro_cobros"])
            self.assertEqual(item["pagos_pendientes"], 1)
            self.assertEqual(item["saldos_pendientes"]["ARS"], 1990000)
            self.assertEqual(item["saldos_pendientes"]["USD"], 0)
            public = Client(self.base, "10.88.9.88")
            self.assertEqual(public.call("GET", "/api/gestion/clientes")[0], 401)
            self.assertEqual(public.call("GET", "/api/gestion/clientes/%d" % cid)[0], 401)
            self.assertEqual(public.call("POST", "/api/gestion/clientes/%d/movimientos" % cid,
                                         {"concepto": "No autorizado"})[0], 401)

        finally:
            self.team.call("DELETE", "/api/clientes/%d" % cid)

    def test_client_list_does_not_send_portal_passwords(self):
        self.portal_access("lista-portal")
        listado = self.team.call("GET", "/api/clientes")[1]
        self.assertFalse(any(c.get("portal_clave") for c in listado))
        self.assertFalse(self.team.call("GET", "/api/clientes/%d" % self.client_id)[1].get("portal_clave"))
        row = next(c for c in read_js("lanzate-datos", "data/clientes.js") if c["id"] == self.client_id)
        self.assertNotIn("clave", row["portal"], "no conservar copia recuperable")

    def test_client_can_delete_a_lead(self):
        clave = self.portal_access("consultas-portal")
        portal = Client(self.base, "10.10.0.1")
        portal.call("POST", "/api/portal/login", {"usuario": "consultas-portal", "clave": clave, "sitio": self.slug})
        Client(self.base, "10.10.0.2").call("POST", "/api/consultas/nueva", {"l": self.landing["id"], "datos": {"nombre": "Ana"}})
        lead_id = next(iter(sim.STORE.get("lz:c:%d" % self.client_id)))
        status, out = portal.call("DELETE", "/api/portal/consultas/%s?sitio=%s" % (lead_id, self.slug))
        self.assertEqual(status, 200, out)
        self.assertNotIn(lead_id, sim.STORE.get("lz:c:%d" % self.client_id) or {})
        self.assertEqual(Client(self.base, "10.10.0.3").call("DELETE", "/api/portal/consultas/%s?sitio=%s" % (lead_id, self.slug))[0], 401)

    def test_borrador_revision_aprobacion_publicacion(self):
        """El borrador nunca actualiza la página pública hasta publicar una versión aprobada."""
        original = next(l for l in read_js("lanzate-datos", "data/landings.js")
                        if l["id"] == self.landing["id"])
        before = sim.repo_file("repositorio-modulos",
                               "l/%s/%s/index.html" % (self.slug, original["slug"]))
        body = {"cliente_id": original["cliente_id"], "nombre": original["nombre"],
                "plan_id": original.get("plan_id") or "express",
                "html": original["html"], "items": original["items"],
                "estilo": original.get("estilo") or "",
                "descripcion": "Descripción de prueba para SEO", "animacion": ""}
        status, draft = self.team.call("PUT", "/api/landings/%d/borrador" % original["id"], body)
        self.assertEqual(status, 200, draft)
        self.assertEqual(draft["borrador_estado"], "borrador")
        self.assertEqual(original["html"], next(l for l in read_js("lanzate-datos", "data/landings.js")
                         if l["id"] == original["id"])["html"])
        self.assertEqual(before, sim.repo_file("repositorio-modulos",
                         "l/%s/%s/index.html" % (self.slug, original["slug"])))
        status, out = self.team.call("POST", "/api/landings/%d/publicar" % original["id"],
                                      {"revision": draft["borrador_revision"]})
        self.assertEqual(status, 409, out)
        # No publicar ni cambiar el HTML público si falla la validación de QA.
        status, out = self.team.call("POST", "/api/landings/%d/revision" % original["id"],
                                      {"revision": draft["borrador_revision"]})
        if status == 400:
            self.assertIn("Corregí", out.get("error", "") or str(out))
            return
        self.assertEqual(status, 200, out)
        self.assertEqual(out["borrador_estado"], "revision")
        status, out = self.team.call("POST", "/api/landings/%d/aprobar" % original["id"],
                                      {"revision": draft["borrador_revision"], "creatividad_confirmada": CREATIVE_IDS})
        self.assertEqual(status, 200, out)
        self.assertEqual(out["borrador_estado"], "aprobado")
        status, out = self.team.call("POST", "/api/landings/%d/publicar" % original["id"],
                                      {"revision": draft["borrador_revision"]})
        self.assertEqual(status, 200, out)
        self.assertEqual(out["borrador_estado"], "sin_borrador")
        self.assertEqual(self.team.call("GET", "/api/landings/%d/borrador" % original["id"])[1]["borrador_estado"],
                         "sin_borrador")

    def test_borrador_nuevo_no_crea_pagina_publica_y_se_puede_descartar(self):
        original = self.landing
        body = {"cliente_id": original["cliente_id"], "nombre": "Borrador QA no publicar",
                "plan_id": original.get("plan_id") or "express", "html": original["html"],
                "items": original["items"], "descripcion": "Descripción de control"}
        status, result = self.team.call("POST", "/api/borradores", body)
        self.assertEqual(status, 200, result)
        self.assertFalse(result["publicada"])
        self.assertEqual(result["borrador_estado"], "borrador")
        row = next(l for l in read_js("lanzate-datos", "data/landings.js") if l["id"] == result["id"])
        self.assertEqual(row.get("html"), "")
        self.assertEqual(self.team.call("GET", "/api/landings/%d" % result["id"])[1]["borrador_estado"],
                         "borrador")
        public = "/l/%s/%s/" % (self.slug, row["slug"])
        self.assertEqual(self.team.call("GET", public, raw=True)[0], 404)
        status, discard = self.team.call("DELETE", "/api/landings/%d/borrador" % result["id"],
                                         {"revision": result["borrador_revision"]})
        self.assertEqual(status, 200, discard)
        self.assertFalse(any(l["id"] == result["id"] for l in read_js("lanzate-datos", "data/landings.js")))

    def test_borrador_privado_control_de_revision(self):
        original = self.landing
        body = {"cliente_id": original["cliente_id"], "nombre": original["nombre"],
                "plan_id": original.get("plan_id") or "express",
                "html": original["html"], "items": original["items"]}
        status, draft = self.team.call("PUT", "/api/landings/%d/borrador" % original["id"], body)
        self.assertEqual(status, 200, draft)
        anon = Client(self.base, "10.88.9.1")
        self.assertEqual(anon.call("GET", "/api/landings/%d/borrador/vista" % original["id"])[0], 401)
        self.assertEqual(anon.call("GET", "/api/landings/%d/borrador" % original["id"])[0], 401)
        body["base_revision"] = draft["borrador_revision"] - 1
        self.assertEqual(self.team.call("PUT", "/api/landings/%d/borrador" % original["id"], body)[0], 409)

    def test_publish(self):
        before = read_js("lanzate-datos", "data/landings.js")
        status, out = self.team.call("POST", "/api/publicar", {"mensaje": "Prueba"})
        self.assertEqual(status, 200, out)
        self.assertTrue(all(r["ok"] for r in out["resultados"]), out)
        self.assertEqual(out["armado"], "comparar")
        armado = next(r for r in out["resultados"] if r["carpeta"] == "Armado desde los datos")
        if armado_url():
            # Por defecto el servidor arma cada landing desde sus datos y solo compara: no cambia lo guardado.
            self.assertRegex(armado["detalle"], r"de \d+ landings dan igual", armado)
        self.assertEqual([l.get("html") for l in before], [l.get("html") for l in read_js("lanzate-datos", "data/landings.js")])

    # --- Versiones, direcciones viejas y sitemap ---------------------------------------------
    def test_catalog_reference_is_private_and_downloadable(self):
        anon = Client(self.base, "10.0.8.9")
        self.assertEqual(anon.call("GET", "/api/catalogo/demos")[0], 401)
        status, entries = self.team.call("GET", "/api/catalogo/demos")
        self.assertEqual(status, 200, entries)
        self.assertEqual(len(entries), 6)
        status, client = self.team.call("POST", "/api/clientes", {"nombre": "Catálogo QA", "tipo_cliente": "demo"})
        self.assertEqual(status, 200, client)
        copies = []
        try:
            self.assertEqual(self.team.call("POST", "/api/propuestas/usar", {"cliente_id": client["id"], "archivo": "../server.py"})[0], 404)
            for entry in (entries[0], entries[-1]):
                endpoint = "/api/propuestas/usar" if entry["origen"] == "propuesta" else "/api/demos/usar"
                status, copy = self.team.call("POST", endpoint, {"cliente_id": client["id"], "archivo": entry["archivo"]})
                self.assertEqual(status, 200, copy)
                copies.append(copy)
                self.assertTrue(copy["manual_html"])
                self.assertFalse(copy["publicada"])
                self.assertEqual(copy["cliente_id"], client["id"])
                self.assertIsNone(sim.repo_file("repositorio-modulos", "l/%s/%s/index.html" % (client["slug"], copy["slug"])))
                path = "/api/landings/%d" % copy["id"]
                self.assertEqual(anon.call("GET", path + "/fuente", raw=True)[0], 401)
                code, raw = self.team.call("GET", path + "/fuente", raw=True)
                self.assertEqual(code, 200)
                self.assertIn(b"<base href=", raw)
                self.assertEqual(self.team.call("GET", path + "/borrador/vista", raw=True)[0], 409)
                self.assertEqual(self.team.call("POST", path + "/publicar", {"revision": copy["borrador_revision"]})[0], 409)
        finally:
            for copy in copies:
                self.team.call("DELETE", "/api/landings/%d" % copy["id"])
            self.team.call("DELETE", "/api/clientes/%d" % client["id"])



    def test_creative_rules_preserve_existing_quality_settings(self):
        anon = Client(self.base, "10.0.8.35")
        self.assertEqual(anon.call("GET", "/api/reglas")[0], 401)
        status, original = self.team.call("GET", "/api/reglas")
        self.assertEqual(status, 200, original)
        self.assertEqual([r["id"] for r in original["creatividad"]["reglas"]], CREATIVE_IDS)
        self.assertEqual(original["creatividad"]["modalidad"], "revision_humana")
        try:
            changed = dict(original, creatividad={"reglas":[]})
            status, saved = self.team.call("PUT", "/api/reglas", changed)
            self.assertEqual(status, 200, saved)
            self.assertEqual(saved["creatividad"], original["creatividad"])
            self.assertEqual(saved["estructura"], original["estructura"])
            self.assertEqual(saved["textos"], original["textos"])
            self.assertEqual(saved["imagenes"], original["imagenes"])
        finally:
            self.team.call("PUT", "/api/reglas", original)

    def test_manual_html_upload_review_and_export(self):
        anon = Client(self.base, "10.0.8.19")
        source = '<!doctype html><html lang="es"><head><title>Web QA</title><meta name="description" content="Una descripción de prueba."><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main><h1>Negocio QA</h1><p>Contenido revisado.</p></main></body></html>'
        status, client = self.team.call("POST", "/api/clientes", {"nombre": "HTML a medida QA", "tipo_cliente": "demo"})
        self.assertEqual(status, 200, client)
        copy = None
        try:
            payload = {"cliente_id": client["id"], "nombre": "Web propia", "html": source}
            self.assertEqual(anon.call("POST", "/api/landings/manual", payload)[0], 401)
            self.assertEqual(self.team.call("POST", "/api/landings/manual", dict(payload, html="<p>incompleto</p>"))[0], 400)
            status, copy = self.team.call("POST", "/api/landings/manual", payload)
            self.assertEqual(status, 200, copy)
            self.assertTrue(copy["manual_html"])
            self.assertFalse(copy["publicada"])
            self.assertEqual(self.team.call("POST", "/api/landings/manual", payload)[0], 409)
            path = "/api/landings/%d" % copy["id"]
            self.assertEqual(anon.call("GET", path + "/fuente/vista", raw=True)[0], 401)
            request = urllib.request.Request(self.base + path + "/fuente/vista", headers={"Cookie": "; ".join("%s=%s" % kv for kv in self.team.cookies.items()), "X-Real-IP": self.team.ip})
            with urllib.request.urlopen(request, timeout=30) as resp:
                self.assertEqual(resp.status, 200)
                csp = resp.headers.get("Content-Security-Policy", "")
                self.assertIn("sandbox allow-scripts;", csp)
                self.assertNotIn("allow-same-origin", csp)
                self.assertIn("connect-src 'none'", csp)
                self.assertIn(b"Negocio QA", resp.read())
            status, qa = self.team.call("GET", path + "/fuente/qa")
            self.assertEqual(status, 200, qa)
            self.assertTrue(qa["apto_para_revision"], qa)
            rev = qa["revision"]
            pack = path + "/fuente/paquete?aprobada_revision=%d" % rev
            self.assertEqual(anon.call("GET", pack, raw=True)[0], 401)
            self.assertEqual(self.team.call("GET", pack, raw=True)[0], 409)
            self.assertEqual(self.team.call("POST", path + "/revision", {"revision": rev})[0], 200)
            self.assertEqual(self.team.call("POST", path + "/aprobar", {"revision": rev})[0], 409)
            self.assertEqual(self.team.call("POST", path + "/aprobar", {"revision": rev, "confirmado": True})[0], 409)
            self.assertEqual(self.team.call("POST", path + "/aprobar", {"revision": rev, "confirmado": True, "creatividad_confirmada": CREATIVE_IDS[:-1]})[0], 409)
            self.assertEqual(self.team.call("POST", path + "/aprobar", {"revision": rev, "confirmado": True, "creatividad_confirmada": CREATIVE_IDS})[0], 200)
            qa = self.team.call("GET", path + "/fuente/qa")[1]
            self.assertTrue(qa["exportacion_aprobada"])
            self.assertEqual(qa["creatividad_revision"]["revision"], rev)
            self.assertEqual(qa["creatividad_revision"]["criterios"], CREATIVE_IDS)
            self.assertTrue(qa["publicacion_independiente"]["lista"], qa)
            status, blob = self.team.call("GET", pack, raw=True)
            self.assertEqual(status, 200)
            with zipfile.ZipFile(io.BytesIO(blob)) as archive:
                self.assertEqual(set(archive.namelist()), {"public/index.html", "VERSION.json", "LEEME.txt"})
                self.assertEqual(archive.read("public/index.html"), source.encode("utf-8"))
                manifest = json.loads(archive.read("VERSION.json"))
                self.assertEqual(manifest["revision"], rev)
                self.assertEqual(manifest["sha256"], hashlib.sha256(source.encode("utf-8")).hexdigest())
            self.assertEqual(self.team.call("GET", path + "/fuente?aprobada_revision=%d" % rev, raw=True), (200, source.encode("utf-8")))
            self.assertEqual(self.team.call("POST", path + "/publicar", {"revision": rev})[0], 409)
            self.assertIsNone(sim.repo_file("repositorio-modulos", "l/%s/%s/index.html" % (client["slug"], copy["slug"])))
            self.assertEqual(self.team.call("PUT", path + "/fuente", {"revision": rev - 1, "html": source})[0], 409)
            bad = source.replace("<p>Contenido revisado.</p>", '<img src="foto.jpg">')
            status, saved = self.team.call("PUT", path + "/fuente", {"revision": rev, "html": bad})
            self.assertEqual(status, 200, saved)
            self.assertEqual(saved["borrador_estado"], "borrador")
            status, qa = self.team.call("GET", path + "/fuente/qa")
            self.assertEqual(status, 200, qa)
            self.assertFalse(qa["exportacion_aprobada"])
            self.assertEqual(self.team.call("GET", pack, raw=True)[0], 409)
            self.assertEqual(self.team.call("GET", path + "/fuente?aprobada_revision=%d" % rev, raw=True)[0], 409)
            self.assertFalse(qa["apto_para_revision"])
            self.assertTrue(any("alt" in item for item in qa["errores"]))
            self.assertEqual(self.team.call("POST", path + "/revision", {"revision": qa["revision"]})[0], 400)
        finally:
            if copy and "id" in copy:
                self.team.call("DELETE", "/api/landings/%d" % copy["id"])
            self.team.call("DELETE", "/api/clientes/%d" % client["id"])


    def test_manual_html_release_rejects_missing_assets_and_admin_dependencies(self):
        source = '<!doctype html><html lang="es"><head><title>QA</title><meta name="description" content="Web QA."><meta name="viewport" content="width=device-width"><base href="https://host.test/"><style>p{background:url(assets/bg.png)}</style><script src="https://www.lanzate.com.ar/api/secret"></script></head><body><main><h1>QA</h1><img src="photo.jpg" alt="Foto"><a href="contacto.html">Contacto</a></main></body></html>'
        status, client = self.team.call("POST", "/api/clientes", {"nombre": "Paquete QA", "tipo_cliente": "demo"})
        self.assertEqual(status, 200, client)
        copy = None
        try:
            status, copy = self.team.call("POST", "/api/landings/manual", {"cliente_id": client["id"], "nombre": "Web con recursos", "html": source})
            self.assertEqual(status, 200, copy)
            path = "/api/landings/%d" % copy["id"]
            rev = copy["borrador_revision"]
            self.assertEqual(self.team.call("POST", path + "/revision", {"revision": rev})[0], 200)
            self.assertEqual(self.team.call("POST", path + "/aprobar", {"revision": rev, "confirmado": True, "creatividad_confirmada": CREATIVE_IDS})[0], 200)
            code, qa = self.team.call("GET", path + "/fuente/qa")
            self.assertEqual(code, 200)
            check = qa["publicacion_independiente"]
            self.assertFalse(check["lista"])
            self.assertGreaterEqual(len(check["errores"]), 5, check)
            self.assertEqual(self.team.call("GET", path + "/fuente/paquete?aprobada_revision=%d" % rev, raw=True)[0], 409)
            portable = source.replace('<base href="https://host.test/">', '').replace('assets/bg.png', 'https://host.test/bg.png').replace('https://www.lanzate.com.ar/api/secret', 'https://host.test/site.js').replace('photo.jpg', 'https://host.test/photo.jpg').replace('contacto.html', '#contacto')
            status, saved = self.team.call("PUT", path + "/fuente", {"revision": rev, "html": portable})
            self.assertEqual(status, 200, saved)
            rev = saved["borrador_revision"]
            self.assertEqual(self.team.call("POST", path + "/revision", {"revision": rev})[0], 200)
            self.assertEqual(self.team.call("POST", path + "/aprobar", {"revision": rev, "confirmado": True, "creatividad_confirmada": CREATIVE_IDS})[0], 200)
            self.assertTrue(self.team.call("GET", path + "/fuente/qa")[1]["publicacion_independiente"]["lista"])
            self.assertEqual(self.team.call("GET", path + "/fuente/paquete?aprobada_revision=%d" % rev, raw=True)[0], 200)
        finally:
            if copy and "id" in copy:
                self.team.call("DELETE", "/api/landings/%d" % copy["id"])
            self.team.call("DELETE", "/api/clientes/%d" % client["id"])


    def test_hosting_record_manual_release_and_renewal_alerts(self):
        anon = Client(self.base, "10.0.8.25")
        source = '<!doctype html><html lang="es"><head><title>Web QA</title><meta name="description" content="Web ficticia QA"><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main><h1>Hosting QA</h1></main></body></html>'
        status, client = self.team.call("POST", "/api/clientes", {"nombre": "Alojamiento QA", "tipo_cliente": "real"})
        self.assertEqual(status, 200, client)
        copy = None
        endpoint = "/api/clientes/%d/alojamientos" % client["id"]
        try:
            status, copy = self.team.call("POST", "/api/landings/manual", {"cliente_id": client["id"], "nombre": "Web QA alojamiento", "html": source})
            self.assertEqual(status, 200, copy)
            lid, rev = copy["id"], copy["borrador_revision"]
            path = "/api/landings/%d" % lid
            self.assertEqual(anon.call("GET", endpoint)[0], 401)
            status, initial = self.team.call("GET", endpoint)
            self.assertEqual(status, 200, initial)
            self.assertEqual(initial["webs"][0]["registro"], {})
            self.assertEqual(initial["revision"], 0)
            body = {"revision": 0, "landing_id": lid, "estado": "preparacion", "proveedor": "hostinger", "titular": "cliente", "dominio": "negocio-qa.com.ar", "url_publica": "https://negocio-qa.com.ar/", "renovacion_dominio": "2000-01-01", "renovacion_hosting": "2000-01-02", "fecha_publicacion": "", "revision_publicar": rev}
            self.assertEqual(anon.call("PUT", endpoint, body)[0], 401)
            self.assertEqual(self.team.call("PUT", endpoint, dict(body, dominio="www.lanzate.com.ar"))[0], 400)
            self.assertEqual(self.team.call("PUT", endpoint, dict(body, url_publica="https://otra-web.com.ar/"))[0], 400)
            self.assertEqual(self.team.call("PUT", endpoint, dict(body, landing_id=self.landing["id"]))[0], 404)
            status, record = self.team.call("PUT", endpoint, body)
            self.assertEqual(status, 200, record)
            self.assertEqual(record["webs"][0]["registro"]["estado"], "preparacion")
            self.assertEqual(self.team.call("PUT", endpoint, body)[0], 409)
            saved = dict(body, revision=record["revision"], estado="publicada_externa", fecha_publicacion="2000-01-01")
            self.assertEqual(self.team.call("PUT", endpoint, saved)[0], 400)
            saved["confirmado"] = True
            self.assertEqual(self.team.call("PUT", endpoint, saved)[0], 409)
            self.assertEqual(self.team.call("POST", path + "/revision", {"revision":rev})[0], 200)
            self.assertEqual(self.team.call("POST", path + "/aprobar", {"revision":rev,"confirmado":True,"creatividad_confirmada":CREATIVE_IDS})[0], 200)
            status, published = self.team.call("PUT", endpoint, saved)
            self.assertEqual(status, 200, published)
            self.assertEqual(published["webs"][0]["registro"]["revision_publicada"], rev)
            self.assertFalse(published["webs"][0]["publicada_constructor"])
            self.assertIsNone(sim.repo_file("repositorio-modulos", "l/%s/%s/index.html" % (client["slug"], copy["slug"])))
            commercial = self.team.call("GET", "/api/gestion/clientes/%d" % client["id"])[1]
            self.assertEqual(commercial["resumen_360"]["externas_registradas"], 1)
            alerts = [a for a in commercial["alertas"] if a["tipo"] == "alojamiento"]
            self.assertEqual(len(alerts), 2)
            self.assertTrue(all(a["prioridad"] == 0 and a["url"].endswith("#gcHostingTitle") for a in alerts))
            dashboard = self.team.call("GET", "/api/gestion/clientes")[1]
            self.assertTrue(any(a["cliente_id"] == client["id"] and a["tipo"] == "alojamiento" for a in dashboard["alertas"]))
            self.assertIsNotNone(sim.repo_file("lanzate-datos", "alojamientos/%d.json" % client["id"]))
            self.assertIsNone(sim.repo_file("repositorio-modulos", "alojamientos/%d.json" % client["id"]))
            status, edited = self.team.call("PUT", path + "/fuente", {"revision": rev, "html": source.replace("Hosting QA", "Hosting actualizado")})
            self.assertEqual(status, 200, edited)
            current = self.team.call("GET", endpoint)[1]
            self.assertTrue(current["webs"][0]["actualizacion_pendiente"])
            saved.update(revision=current["revision"], revision_publicar=edited["borrador_revision"], actualizar_revision=True)
            self.assertEqual(self.team.call("PUT", endpoint, saved)[0], 409)
            saved["actualizar_revision"] = False
            status, metadata = self.team.call("PUT", endpoint, saved)
            self.assertEqual(status, 200, metadata)
            self.assertEqual(metadata["webs"][0]["registro"]["revision_publicada"], rev)
            self.assertTrue(metadata["webs"][0]["actualizacion_pendiente"])
            self.assertEqual(self.team.call("DELETE", path)[0], 200)
            copy = None
            self.assertEqual(self.team.call("GET", endpoint)[1]["webs"], [])
            record_file = json.loads(sim.repo_file("lanzate-datos", "alojamientos/%d.json" % client["id"]))
            self.assertEqual(record_file["webs"], {})
        finally:
            if copy and "id" in copy:
                self.team.call("DELETE", "/api/landings/%d" % copy["id"])
            self.team.call("DELETE", "/api/clientes/%d" % client["id"])

    def test_duplicate_to_another_client_creates_private_draft(self):
        status, target = self.team.call("POST", "/api/clientes", {
            "nombre": "Destino de copia QA", "tipo_cliente": "demo"})
        self.assertEqual(status, 200, target)
        lid = self.landing["id"]
        endpoint = "/api/landings/%d/duplicate" % lid
        original = next(r for r in read_js("lanzate-datos", "data/landings.js") if r["id"] == lid)
        copies = []
        try:
            self.assertEqual(Client(self.base, "10.0.8.5").call("POST", endpoint, {"cliente_id": target["id"]})[0], 401)
            self.assertEqual(self.team.call("POST", endpoint, {"cliente_id": 0})[0], 400)
            self.assertEqual(self.team.call("POST", endpoint, {"cliente_id": 99999999})[0], 404)
            for _ in range(2):
                status, copy = self.team.call("POST", endpoint, {"cliente_id": target["id"]})
                self.assertEqual(status, 200, copy)
                copies.append(copy)
                self.assertEqual(copy["cliente_id"], target["id"])
                self.assertEqual(copy["borrador_estado"], "borrador")
                self.assertFalse(copy["publicada"])
                self.assertFalse(copy["disponible"])
                self.assertIsNone(sim.repo_file("repositorio-modulos", "l/%s/%s/index.html" % (target["slug"], copy["slug"])))
                draft = json.loads(sim.repo_file("lanzate-datos", "borradores/%d.json" % copy["id"]))
                self.assertEqual(draft["contenido"]["cliente_id"], target["id"])
                self.assertEqual(draft["contenido"]["items"], original["items"])
                self.assertNotIn("medicion", draft["contenido"])
                self.assertNotIn("rutas_anteriores", draft["contenido"])
            self.assertNotEqual(copies[0]["slug"], copies[1]["slug"])
            self.assertEqual(original, next(r for r in read_js("lanzate-datos", "data/landings.js") if r["id"] == lid))
        finally:
            for copy in copies:
                self.team.call("DELETE", "/api/landings/%d" % copy["id"])
            self.team.call("DELETE", "/api/clientes/%d" % target["id"])

    def test_versions_and_old_address_redirect(self):
        status, copy = self.team.call("POST", "/api/landings/%d/duplicate" % self.landing["id"])
        self.assertEqual(status, 200, copy)
        lid = copy["id"]
        row = next(l for l in read_js("lanzate-datos", "data/landings.js") if l["id"] == lid)
        body = {"cliente_id": row["cliente_id"], "nombre": row["nombre"], "html": row["html"], "items": row["items"],
                "estilo": row.get("estilo") or "", "descripcion": "Primera descripción", "animacion": row.get("animacion") or ""}
        self.assertEqual(self.team.call("PUT", "/api/landings/%d" % lid, body)[0], 200)
        status, versions = self.team.call("GET", "/api/landings/%d/versiones" % lid)
        self.assertEqual(status, 200, versions)
        self.assertEqual(len(versions), 1, versions)
        self.assertEqual(versions[0]["nombre"], row["nombre"])
        # Guardar lo mismo otra vez no suma una versión repetida... pero cambiar el nombre sí, y mueve la dirección.
        old_slug = copy["slug"]
        renamed = dict(body, nombre="Nombre nuevo de prueba")
        status, saved = self.team.call("PUT", "/api/landings/%d" % lid, renamed)
        self.assertEqual(status, 200, saved)
        versions = self.team.call("GET", "/api/landings/%d/versiones" % lid)[1]
        self.assertEqual([v["nombre"] for v in versions], [row["nombre"], row["nombre"]])
        status, old = self.team.call("GET", "/api/landings/%d/versiones?fecha=%d" % (lid, versions[-1]["fecha"]))
        self.assertEqual(status, 200, old)
        self.assertEqual(old["items"], row["items"])
        # La dirección vieja redirige (301) a la nueva, y queda una página de redirección para la copia estática.
        status, _ = Client(self.base, "10.0.9.1").call("GET", "/l/%s/%s/" % (self.slug, old_slug), raw=True)
        self.assertEqual(status, 301)
        stub = sim.repo_file("repositorio-modulos", "l/%s/%s/index.html" % (self.slug, old_slug)).decode("utf-8")
        self.assertIn('content="/l/%s/%s/"' % (self.slug, saved["slug"]), stub)
        self.assertIn("http-equiv=\"refresh\"", stub)
        status, page = Client(self.base, "10.0.9.1").call("GET", "/l/%s/%s/" % (self.slug, saved["slug"]), raw=True)
        self.assertEqual(status, 200)
        # Al publicar, la redirección se mantiene (no se borra como carpeta huérfana).
        self.team.call("POST", "/api/publicar", {"mensaje": "Prueba de redirección"})
        self.assertIsNotNone(sim.repo_file("repositorio-modulos", "l/%s/%s/index.html" % (self.slug, old_slug)))
        # Al eliminar la landing se van también su redirección y sus versiones.
        self.assertEqual(self.team.call("DELETE", "/api/landings/%d" % lid)[0], 200)
        self.assertIsNone(sim.repo_file("repositorio-modulos", "l/%s/%s/index.html" % (self.slug, old_slug)))
        self.assertIsNone(sim.repo_file("lanzate-datos", "versiones/%d.json" % lid))

    def test_publication_rejects_invalid_structure_without_changing_saved_landing(self):
        row = next(l for l in read_js("lanzate-datos", "data/landings.js") if l["id"] == self.landing["id"])
        before = sim.repo_file("lanzate-datos", "data/landings.js")
        for markup in ("<html><body><p>Sin contenido principal</p></body></html>",
                       "<html><body><main><p>Sin encabezado</p></main></body></html>",
                       "<html><body><main><h1>Uno</h1><h1>Dos</h1></main></body></html>"):
            with self.subTest(markup=markup):
                body = {"cliente_id": row["cliente_id"], "nombre": row["nombre"],
                        "html": markup, "items": row["items"]}
                status, out = self.team.call("PUT", "/api/landings/%d" % row["id"], body)
                self.assertEqual(status, 400, out)
                self.assertEqual(sim.repo_file("lanzate-datos", "data/landings.js"), before)

    def test_sitemap_has_dates_and_business_data_only_for_real_clients(self):
        status, client = self.team.call("POST", "/api/clientes", {
            "nombre": "Negocio Real", "tipo_cliente": "real", "telefono": "+54 11 4555-1234", "email": "hola@negocioreal.com.ar",
            "direccion": "Av. Corrientes 1234, CABA", "instagram": "@negocioreal"})
        self.assertEqual(status, 200, client)
        row = next(l for l in read_js("lanzate-datos", "data/landings.js") if l["id"] == self.landing["id"])
        clean = re.sub(r"(?i)example\.(com|net|org)", "negocioreal.com.ar", row["html"])
        clean = re.sub(r"(?i)\b(marca|calle) ejemplo\b", "Negocio Real", clean)
        body = {"cliente_id": client["id"], "nombre": "Inicio", "html": clean, "items": row["items"],
                "estilo": row.get("estilo") or "", "descripcion": "Un negocio de prueba", "animacion": ""}
        status, saved = self.team.call("POST", "/api/landings", body)
        self.assertEqual(status, 200, saved)
        self.assertEqual(self.team.call("PUT", "/api/landings/%d" % saved["id"], {"ejemplo": True})[0], 400)
        page = sim.repo_file("repositorio-modulos", "l/%s/inicio/index.html" % client["slug"]).decode("utf-8")
        data = json.loads(page.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(data["telephone"], "+541145551234")
        self.assertEqual(data["sameAs"], ["https://www.instagram.com/negocioreal"])
        self.assertEqual(data["address"]["streetAddress"], "Av. Corrientes 1234, CABA")
        sitemap = sim.repo_file("repositorio-modulos", "sitemap.xml").decode("utf-8")
        self.assertRegex(sitemap, r"/l/%s/inicio/</loc><lastmod>\d{4}-\d{2}-\d{2}</lastmod>" % client["slug"])
        self.team.call("DELETE", "/api/landings/%d" % saved["id"])
        self.team.call("DELETE", "/api/clientes/%d" % client["id"])

    def test_gallery_order_updates_only_example_fields(self):
        # El panel manda ejemplo y ejemplo_orden juntos: no debe tratarse como un guardado completo.
        before = next(l for l in read_js("lanzate-datos", "data/landings.js") if l["id"] == self.landing["id"])
        status, out = self.team.call("PUT", "/api/landings/%d" % self.landing["id"], {"ejemplo": True, "ejemplo_orden": 3})
        self.assertEqual(status, 200, out)
        self.assertEqual(out["ejemplo_orden"], 3)
        after = next(l for l in read_js("lanzate-datos", "data/landings.js") if l["id"] == self.landing["id"])
        self.assertEqual(after["html"], before["html"])
        self.assertEqual(after["items"], before["items"])
        self.assertEqual(self.team.call("PUT", "/api/landings/%d" % self.landing["id"], {"ejemplo": True, "ejemplo_orden": -1})[0], 400)


@unittest.skipUnless(armado_url(), "hace falta Node con jsdom (npm ci)")
class DataBuildTest(unittest.TestCase):
    """LANZATE_ARMADO=datos: Publicar arma las landings en el servidor, sin abrir el constructor."""
    EXTRA_ENV = {"LANZATE_ARMADO": "datos"}
    setUpClass = classmethod(ApiTest.setUpClass.__func__)
    tearDownClass = classmethod(ApiTest.tearDownClass.__func__)

    def setUp(self):
        sim.reset_redis()

    def test_publish_only_syncs_previously_approved_data(self):
        """Incluso con LANZATE_ARMADO=datos, publicar global no reescribe ninguna landing."""
        status, session = self.team.call("GET", "/api/sesion")
        self.assertEqual(session["armado"], "datos")
        before = read_js("lanzate-datos", "data/landings.js")
        status, out = self.team.call("POST", "/api/publicar", {"mensaje": "Sincronizar aprobadas"})
        self.assertEqual(status, 200, out)
        self.assertTrue(all(r["ok"] for r in out["resultados"]), out)
        armado = next(r for r in out["resultados"] if r["carpeta"] == "Armado desde los datos")
        self.assertIn("dan igual", armado["detalle"])
        after = read_js("lanzate-datos", "data/landings.js")
        self.assertEqual([row.get("html") for row in before], [row.get("html") for row in after])
        self.assertEqual([row.get("items") for row in before], [row.get("items") for row in after])
        # La función de armado mantiene su firma obligatoria.
        request = urllib.request.Request(armado_url() + "/api/armar", data=b'{"pedidos": []}', method="POST")
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request, timeout=10)
        self.assertEqual(error.exception.code, 403)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        if ARMADO.get("proc"):
            ARMADO["proc"].terminate()
