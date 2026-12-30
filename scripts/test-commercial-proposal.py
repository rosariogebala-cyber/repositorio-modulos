"""Pruebas aisladas: propuesta a medida y borrador sin plan fijo."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
import commercial_proposals as cp

class ProposalTest(unittest.TestCase):
    def test_brief_prospect_can_quote_then_confirm_without_duplicate(self):
        brief_id="12345678-1234-4234-8234-123456789abc"
        brief={"id":brief_id,"status":"nuevo","payload":{"business":"Negocio de prueba","sector":"Gastronomía","contact":"prueba@example.com"}}
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(server, ROOT=tmp+"/modulos",DATOS_LOCAL=tmp+"/datos",SITIO_VENTA=tmp+"/sitio",FILES=server.LocalFiles()), patch.object(server.studio_panel,"find_brief",return_value=brief) as lookup:
            server.write_data("clientes", [{"id":1,"nombre":"Demo de catálogo","slug":"demo","tipo_cliente":"demo"}])
            server.write_data("landings", [])
            server.write_data("planes", {"planes":[]})
            server.write_data("config", {})
            with self.assertRaises(server.ApiError):
                cp.get(server,1)
            prospect=server.client_from_brief(brief_id)
            cid=prospect["id"]
            self.assertTrue(prospect["es_prospecto"])
            self.assertEqual(prospect["tipo_cliente"],"demo")
            self.assertEqual(server.client_from_brief(brief_id)["id"],cid)
            self.assertEqual(lookup.call_count,1)
            with self.assertRaises(server.ApiError):
                server.client_from_brief(brief_id,confirmar=True)
            draft=cp.mutate(server,cid,{"revision":0,"titulo":"Web original","alcance":"Hero único","mantenimiento":"Soporte","condiciones":"50/50","inicial_centavos":12300,"mensual_centavos":4500},True)
            sent=cp.mutate(server,cid,{"revision":draft["revision"],"id":1,"accion":"enviada","confirmado":True})
            accepted=cp.mutate(server,cid,{"revision":sent["revision"],"id":1,"accion":"aceptada","confirmado":True})
            self.assertTrue(server.get_client(cid)["es_prospecto"])
            self.assertIsNone(server.FILES.read("datos","gestion-clientes/%d.json"%cid))
            brief["status"]="cliente"
            confirmed=server.client_from_brief(brief_id,confirmar=True)
            self.assertEqual(confirmed["id"],cid)
            self.assertEqual(confirmed["tipo_cliente"],"real")
            self.assertFalse(confirmed["es_prospecto"])
            self.assertEqual(cp.get(server,cid),accepted)
            self.assertEqual(len(server.list_clients()),2)
            self.assertEqual(server.client_from_brief(brief_id,confirmar=True)["id"],cid)
            self.assertEqual(len(server.list_clients()),2)

    def test_proposal_and_no_plan(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(server, ROOT=tmp + "/modulos",
                DATOS_LOCAL=tmp + "/datos", SITIO_VENTA=tmp + "/sitio", FILES=server.LocalFiles()):
            server.write_data("clientes", [{"id": 1, "nombre":"Negocio QA", "slug":"negocio-qa", "tipo_cliente":"real"}])
            server.write_data("landings", [])
            server.write_data("planes", {"planes":[]})
            server.write_data("config", {})
            self.assertEqual(cp.get(server,1), {"revision":0,"propuestas":[]})
            d=cp.mutate(server,1,{"titulo":"Web QA","revision":0},True)
            self.assertIsNone(d["propuestas"][0]["inicial_centavos"])
            with self.assertRaises(server.ApiError):
                cp.mutate(server,1,{"revision":d["revision"],"id":1,"accion":"enviada","confirmado":True})
            body={"revision":d["revision"],"id":1,"accion":"guardar","titulo":"Web QA","alcance":"Hero propio","mantenimiento":"Soporte","condiciones":"50/50","inicial_centavos":300000,"mensual_centavos":100000}
            saved=cp.mutate(server,1,body)
            sent=cp.mutate(server,1,{"revision":saved["revision"],"id":1,"accion":"enviada","confirmado":True})
            with self.assertRaises(server.ApiError):
                cp.mutate(server,1,dict(body,revision=sent["revision"]))
            accepted=cp.mutate(server,1,{"revision":sent["revision"],"id":1,"accion":"aceptada","confirmado":True})
            self.assertEqual(accepted["propuestas"][0]["estado"],"aceptada")
            self.assertIsNone(server.FILES.read("modulos",cp.path(1)))
            self.assertIsNone(server.FILES.read("datos","gestion-clientes/1.json"))
            project=server.draft_workflow.save(server,{"cliente_id":1,"nombre":"Web QA","plan_id":"",
                "html":"<!doctype html><html><body><main><h1>QA</h1></main></body></html>",
                "items":[{"id":"hero-full-1","html":"<h1>QA</h1>"}],"descripcion":"Web de prueba"})
            self.assertEqual(project["borrador_estado"],"borrador")
            self.assertEqual(project["plan_id"],"")
            self.assertFalse(project["publicada"])
            self.assertEqual(server.get_landing(project["id"])["plan_id"],"")
            self.assertIsNone(server.FILES.read("modulos","l/negocio-qa/web-qa/index.html"))
            # Un borrador sin cliente puede copiarse a otra ficha, sin cambiar el original.
            original=server.read_data("landings",[])[0]
            original.update(cliente_id=None,ruta_cliente="origen-qa",tipo_cliente_archivado="real")
            server.write_data("landings",[original])
            clone=server.duplicate_landing(original["id"],1)
            self.assertEqual(clone["cliente_id"],1)
            self.assertEqual(clone["plan_id"],"")
            self.assertFalse(clone["publicada"])
            self.assertIsNone(server.get_landing(original["id"])["cliente_id"])

if __name__=="__main__": unittest.main()
