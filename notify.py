"""Aviso por email de cada consulta nueva (Sprint 3).

Se activa solo si están las variables de entorno:
- RESEND_API_KEY: clave de https://resend.com (el plan gratis alcanza para empezar).
- LANZATE_AVISOS_DESDE: remitente verificado en Resend, por ejemplo «Lanzate <avisos@lanzate.com.ar>».
- LANZATE_AVISOS_COPIA (opcional): un email que recibe copia de todas las consultas (por ejemplo, el de Ro).

Sin esas variables no se manda nada y la consulta se guarda igual. Un error al enviar nunca hace fallar la consulta.
"""
import html
import json
import os
import re
import urllib.request

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
API = "https://api.resend.com/emails"
TIMEOUT = 5


def configured():
    return bool(os.environ.get("RESEND_API_KEY") and os.environ.get("LANZATE_AVISOS_DESDE"))


def recipients(client):
    to = [e for e in [str(client.get("email") or "").strip()] if EMAIL_RE.match(e)]
    copy = str(os.environ.get("LANZATE_AVISOS_COPIA") or "").strip()
    bcc = [copy] if EMAIL_RE.match(copy) and copy not in to else []
    if not to and bcc:
        to, bcc = bcc, []
    return to, bcc


def message(client, lead):
    kind = "un pedido de turno" if lead.get("tipo") == "turno" else "una consulta"
    rows = "".join("<tr><th align='left' style='padding:4px 12px 4px 0'>%s</th><td style='padding:4px 0'>%s</td></tr>"
                   % (html.escape(str(k).replace("_", " ").capitalize()), html.escape(str(v)))
                   for k, v in (lead.get("datos") or {}).items())
    body = ("<p>Hola, %s:</p><p>Recibiste %s desde «%s».</p><table>%s</table>"
            "<p style='color:#666'>Respondé desde tu portal o directamente a la persona. Aviso automático de Lanzate.</p>"
            % (html.escape(client.get("nombre") or ""), kind, html.escape(lead.get("landing") or "tu página"), rows))
    subject = "Nueva %s en %s" % ("solicitud de turno" if lead.get("tipo") == "turno" else "consulta", lead.get("landing") or "tu página")
    return subject[:150], body


def send_lead(client, lead, opener=urllib.request.urlopen):
    """Manda el aviso. Devuelve True si se envió; False si no está configurado, no hay destinatario o falló."""
    if not configured() or not client:
        return False
    to, bcc = recipients(client)
    if not to:
        return False
    subject, body = message(client, lead)
    payload = {"from": os.environ["LANZATE_AVISOS_DESDE"], "to": to, "subject": subject, "html": body}
    if bcc:
        payload["bcc"] = bcc
    reply = str((lead.get("datos") or {}).get("email") or "").strip()
    if EMAIL_RE.match(reply):
        payload["reply_to"] = reply
    request = urllib.request.Request(API, data=json.dumps(payload).encode("utf-8"), method="POST", headers={
        "Authorization": "Bearer " + os.environ["RESEND_API_KEY"], "Content-Type": "application/json"})
    try:
        with opener(request, timeout=TIMEOUT) as response:
            return 200 <= response.status < 300
    except Exception:
        return False
