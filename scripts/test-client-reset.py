"""Prueba aislada: no usa datos de producción ni comunica con GitHub."""
import copy
import tempfile
import unittest
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


class ResetClientsTest(unittest.TestCase):
    def test_reset_keeps_projects_and_files_and_reserves_identity(self):
        with tempfile.TemporaryDirectory() as temp, patch.multiple(
            server, ROOT=temp + "/modulos", DATOS_LOCAL=temp + "/datos",
            SITIO_VENTA=temp + "/sitio", FILES=server.LocalFiles()
        ):
            clients = [{"id": 7, "nombre": "Prueba", "slug": "prueba", "tipo_cliente": "real", "portal": {"usuario": "viejo"}},
                       {"id": 9, "nombre": "Demo", "slug": "demo", "tipo_cliente": "demo"}]
            rows = [{"id": 4, "cliente_id": 7, "nombre": "Proyecto", "slug": "proyecto", "creado": 1, "actualizado": 2,
                     "html": "<h1>Original</h1>", "items": [], "rutas_anteriores": ["anterior/proyecto"]},
                    {"id": 6, "cliente_id": 9, "nombre": "Otro", "slug": "otro", "creado": 1, "actualizado": 2,
                     "html": "", "items": [], "borrador_estado": "borrador"}]
            server.write_data("clientes", clients)
            server.write_data("landings", rows)
            server.write_data("planes", {"planes": []})
            server.write_data("config", {})
            server.FILES.write("modulos", "l/prueba/proyecto/index.html", b"HTML original")
            server.FILES.write("modulos", "l/anterior/proyecto/index.html", b"redirect")
            server.FILES.write("datos", "borradores/6.json", b"borrador original")
            preview = server.reset_clients()
            self.assertEqual(preview["clientes"], 2)
            self.assertEqual(preview["landings"], 2)
            with self.assertRaises(server.ApiError):
                server.reset_clients({"confirmar": "ELIMINAR CLIENTES", "revision": "anterior"})
            self.assertEqual(server.read_data("clientes", []), clients)
            result = server.reset_clients({"confirmar": "ELIMINAR CLIENTES", "revision": preview["revision"]})
            self.assertEqual(result["landings_conservadas"], 2)
            self.assertEqual(server.list_clients(), [])
            remaining = server.list_landings()
            self.assertEqual(len(remaining), 2)
            self.assertTrue(all(x["sin_asignar"] and x["cliente_id"] is None and not x["editor"] for x in remaining))
            self.assertEqual(server.get_landing(4)["url"], "/l/prueba/proyecto/")
            self.assertEqual(server.read_data("landings", [])[0]["html"], rows[0]["html"])
            self.assertEqual(server.FILES.read("datos", "borradores/6.json"), b"borrador original")
            self.assertEqual(server.next_client_id([]), 10)
            self.assertEqual(server.unique_client_slug({"clientes": []}, "Prueba"), "prueba-2")
            with self.assertRaises(server.ApiError):
                server.get_client(7)
            with patch.object(server, "write_site_files"):
                server.render_all()
            self.assertEqual(server.FILES.read("modulos", "l/prueba/proyecto/index.html"), b"HTML original")
            self.assertEqual(server.FILES.read("modulos", "l/anterior/proyecto/index.html"), b"redirect")
            self.assertEqual(server.reset_clients()["clientes"], 0)


if __name__ == "__main__":
    unittest.main()
