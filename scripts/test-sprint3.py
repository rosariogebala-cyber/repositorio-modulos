"""Sprint 3: puntaje de calidad por categoría y aviso por email de consultas."""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import notify  # noqa: E402

# draft_workflow importa cosas livianas; el puntaje no necesita el servidor.
import draft_workflow  # noqa: E402


class Score(unittest.TestCase):
    def test_clean_landing_scores_100(self):
        total, rows = draft_workflow.score([], [])
        self.assertEqual(total, 100)
        self.assertTrue(all(r["puntaje"] == 100 for r in rows))

    def test_issues_land_in_their_category(self):
        total, rows = draft_workflow.score(
            ["Todas las imágenes necesitan un atributo alt; puede estar vacío si la imagen es decorativa."],
            ["La descripción SEO puede mejorarse: procurá entre 70 y 160 caracteres.",
             "Hay imágenes sin dimensiones explícitas; verificá cambios de diseño (CLS).",
             "Falta un canal de contacto confirmado en la ficha del cliente."])
        by = {r["categoria"]: r for r in rows}
        self.assertEqual(by["Accesibilidad"]["errores"], 1)
        self.assertEqual(by["SEO"]["advertencias"], 1)
        self.assertEqual(by["Rendimiento"]["advertencias"], 1)
        self.assertEqual(by["Conversión"]["advertencias"], 1)
        self.assertEqual(by["Accesibilidad"]["puntaje"], 65)
        self.assertLessEqual(total, 69, "con errores obligatorios no puede quedar como lista")

    def test_score_never_negative(self):
        _, rows = draft_workflow.score(["alt"] * 5, [])
        self.assertEqual(min(r["puntaje"] for r in rows), 0)


class FakeResponse:
    status = 202

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class LeadEmail(unittest.TestCase):
    def setUp(self):
        self.env = dict(os.environ)
        os.environ["RESEND_API_KEY"] = "re_test"
        os.environ["LANZATE_AVISOS_DESDE"] = "Lanzate <avisos@lanzate.com.ar>"
        os.environ["LANZATE_AVISOS_COPIA"] = "copia@lanzate.com.ar"
        self.sent = []

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env)

    def opener(self, request, timeout):
        self.sent.append(json.loads(request.data.decode()))
        return FakeResponse()

    def test_sends_to_client_with_copy_and_escapes_data(self):
        lead = {"tipo": "contacto", "landing": "Estética Sol", "datos": {"nombre": "<b>Ana</b>", "email": "ana@correo.com"}}
        ok = notify.send_lead({"nombre": "Estética Sol", "email": "hola@sol.com"}, lead, opener=self.opener)
        self.assertTrue(ok)
        mail = self.sent[0]
        self.assertEqual(mail["to"], ["hola@sol.com"])
        self.assertEqual(mail["bcc"], ["copia@lanzate.com.ar"])
        self.assertEqual(mail["reply_to"], "ana@correo.com")
        self.assertIn("&lt;b&gt;Ana&lt;/b&gt;", mail["html"])
        self.assertNotIn("<b>Ana</b>", mail["html"])

    def test_without_client_email_goes_to_copy(self):
        notify.send_lead({"nombre": "Sol", "email": ""}, {"datos": {"x": "y"}}, opener=self.opener)
        self.assertEqual(self.sent[0]["to"], ["copia@lanzate.com.ar"])

    def test_not_configured_sends_nothing(self):
        del os.environ["RESEND_API_KEY"]
        self.assertFalse(notify.send_lead({"email": "hola@sol.com"}, {"datos": {}}, opener=self.opener))
        self.assertEqual(self.sent, [])

    def test_errors_never_break_the_inquiry(self):
        def broken(request, timeout):
            raise OSError("sin red")
        self.assertFalse(notify.send_lead({"email": "hola@sol.com"}, {"datos": {}}, opener=broken))


if __name__ == "__main__":
    unittest.main(verbosity=1)
