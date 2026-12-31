"""Verifica que el bloqueo no dependa de claves o configuración de facturación."""
import ast
from pathlib import Path

class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status

source = Path(__file__).resolve().parents[1] / "server.py"
tree = ast.parse(source.read_text(encoding="utf8"))
names = {"ia_status", "save_ia_settings", "ia_call"}
functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
assert {n.name for n in functions} == names
def forbidden(*args, **kwargs):
    raise AssertionError("No se deben leer claves ni realizar solicitudes de red.")
scope = {"ApiError": ApiError, "ia_settings": forbidden, "urlopen": forbidden, "Request": forbidden}
exec(compile(ast.Module(body=functions, type_ignores=[]), str(source), "exec"), scope)
status = scope["ia_status"]()
assert status["bloqueada"] is True and status["configurada"] is False and status["presupuesto_adicional_usd"] == 0
for name, args in [("ia_call", ("system", "prompt")), ("save_ia_settings", ({"clave":"fake"},))]:
    try:
        scope[name](*args)
    except ApiError as err:
        assert err.status == 403
    else:
        raise AssertionError("La API de pago no quedó bloqueada")
print("OK: configuración y llamadas facturables bloqueadas sin leer claves ni abrir la red.")

