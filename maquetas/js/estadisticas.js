(function () {
  "use strict";
  const channels = {"whatsapp-brief":"Brief por WhatsApp","mail-brief":"Brief por mail",whatsapp:"Consulta por WhatsApp",mail:"Consulta por mail",acceso:"Pedido de acceso"};
  const byId = id => document.getElementById(id);
  function row(id, cells) {
    const tr = byId(id).insertRow();
    cells.forEach(value => { tr.insertCell().textContent = value; });
  }
  window.Lanzate.api("GET", "/api/studio/estadisticas").then(data => {
    byId("u30").textContent = data.dias30.unicos;
    byId("p30").textContent = data.dias30.pedidos;
    byId("hoy").textContent = data.hoy.unicos;
    data.serie.forEach(d => row("serie", [d.dia.slice(8) + "/" + d.dia.slice(5,7),d.unicos,d.pedidos]));
    const counts = data.dias30.canales || {};
    Object.keys(channels).forEach(key => row("canales", [channels[key],counts[key] || 0]));
    byId("stats-status").hidden = true;
    byId("stats").hidden = false;
  }).catch(() => { byId("stats-status").textContent = "No se pudieron cargar las estadísticas. Volvé a intentar en unos minutos."; });
})();
