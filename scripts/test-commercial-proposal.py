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
