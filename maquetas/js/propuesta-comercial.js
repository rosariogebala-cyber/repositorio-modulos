(function () {
  "use strict";
  var root = document.querySelector("[data-commercial-proposal]");
  if (!root || !window.Lanzate) return;
  var id = Number(new URLSearchParams(location.search).get("id"));
  if (!id) return;
  var endpoint = "/api/clientes/" + id + "/propuestas-comerciales";
  var form = root.querySelector("[data-proposal-form]"), select = root.querySelector("[data-proposal-select]");
  var msg = root.querySelector("[data-proposal-status]"), content = root.querySelector("[data-proposal-content]");
  var summary = root.querySelector("[data-proposal-summary]");
  var save = root.querySelector("[data-proposal-save]"), copy = root.querySelector("[data-proposal-copy]");
  var send = root.querySelector("[data-proposal-send]"), accept = root.querySelector("[data-proposal-accept]");
  var discard = root.querySelector("[data-proposal-discard]"), refresh = root.querySelector("[data-proposal-refresh]");
  var textFields = ["titulo","moneda","alcance","mantenimiento","adicionales","condiciones","plazo","vigencia"];
  var moneyFields = ["inicial_centavos","mensual_centavos"];
  var labels = {borrador:"Borrador editable",enviada:"Envío registrado",aceptada:"Aceptación registrada",descartada:"Descartada"};
  var state, selected, busy = false, dirty = false;
  function notify(text) { msg.textContent = text; }
  function controls() {
    var canEdit = !selected || selected.estado === "borrador";
    textFields.concat(moneyFields).forEach(function (k) { form.elements[k].disabled = busy || !canEdit; });
    save.hidden = !canEdit; copy.hidden = !selected;
    send.hidden = !selected || selected.estado !== "borrador";
    accept.hidden = !selected || selected.estado !== "enviada";
    discard.hidden = !selected || !["borrador","enviada"].includes(selected.estado);
    [save,copy,send,accept,discard,refresh,select].forEach(function (b) { b.disabled = busy; });
    if (dirty) { send.disabled = true; copy.disabled = true; }
  }
  function show() {
    selected = state.propuestas.find(function (p) { return String(p.id) === select.value; }) || null;
    textFields.forEach(function (k) { form.elements[k].value = selected ? selected[k] || (k === "moneda" ? "ARS" : "") : (k === "moneda" ? "ARS" : ""); });
    moneyFields.forEach(function (k) { form.elements[k].value = selected && selected[k] != null ? (selected[k] / 100).toFixed(2) : ""; });
    summary.textContent = selected ? labels[selected.estado] + " · " + new Date(selected.actualizado).toLocaleDateString("es-AR") : "Nueva propuesta personalizada. Completá el alcance y los importes cuando estén definidos.";
    dirty = false; controls();
  }
  function apply(data, preferred) {
    state = data;
    select.replaceChildren();
    if (!data.propuestas.some(function (p) { return p.estado === "borrador"; })) select.appendChild(new Option("Nueva propuesta", ""));
    data.propuestas.slice().reverse().forEach(function (p) { select.appendChild(new Option(p.titulo + " · " + labels[p.estado], String(p.id))); });
    if (preferred != null && Array.from(select.options).some(function (o) { return o.value === String(preferred); })) select.value = String(preferred);
    else if (data.propuestas.length) select.value = String(data.propuestas[data.propuestas.length - 1].id);
    content.hidden = false; show();
  }
  function run(method, body, preferred, success) {
    if (busy) return;
    busy = true; controls(); notify(method === "GET" ? "Actualizando…" : "Guardando…");
    window.Lanzate.api(method, endpoint, body).then(function (data) {
      apply(data, typeof preferred === "function" ? preferred(data) : preferred);
      notify(success);
    }).catch(function (err) { notify(err.message); }).finally(function () { busy = false; controls(); });
  }
  function amount(k) {
    var value = form.elements[k].value.trim();
    if (!value) return null;
    if (!/^\d+(?:\.\d{1,2})?$/.test(value)) throw new Error("Ingresá importes con hasta dos decimales.");
    var parts = value.split(".");
    return Number(parts[0]) * 100 + Number(((parts[1] || "") + "00").slice(0,2));
  }
  select.addEventListener("change", function () {
    if (dirty && !window.confirm("Hay cambios sin guardar. ¿Querés descartarlos?")) {
      select.value = selected ? String(selected.id) : ""; return;
    }
    show();
  });
  form.addEventListener("input", function () { dirty = true; controls(); });
  refresh.addEventListener("click", function () {
    if (!dirty || window.confirm("Hay cambios sin guardar. ¿Actualizar igual?")) run("GET", undefined, select.value, "Propuestas actualizadas.");
  });
  form.addEventListener("submit", function (event) {
    event.preventDefault(); if (!state || busy) return;
    var body = {revision:state.revision};
    try {
      textFields.forEach(function (k) {body[k] = form.elements[k].value.trim();});
      moneyFields.forEach(function (k) {body[k] = amount(k);});
    } catch (error) { notify(error.message); return; }
    if (selected) { body.id = selected.id; body.accion = "guardar"; }
    run(selected ? "PUT" : "POST", body, selected ? selected.id : function (data) { return data.propuestas[data.propuestas.length-1].id; }, "Borrador guardado.");
  });
  function transition(action, message) {
    if (!selected || !state || dirty || busy || !window.confirm(message)) return;
    run("PUT", {id:selected.id,revision:state.revision,accion:action,confirmado:true}, selected.id, "Estado registrado. No se enviaron mensajes ni se realizaron cobros.");
  }
  send.addEventListener("click", function () { transition("enviada","Confirmá que ya enviaste este presupuesto por tu cuenta. El panel no lo enviará."); });
  accept.addEventListener("click", function () { transition("aceptada","Confirmá que el cliente aceptó esta propuesta por escrito. El registro no genera cobros."); });
  discard.addEventListener("click", function () { transition("descartada","¿Descartar esta propuesta? El historial permanecerá disponible."); });
  copy.addEventListener("click", function () {
    if (!selected || dirty) return;
    var p = selected;
    function format(n) { return n == null ? "Por definir" : new Intl.NumberFormat("es-AR",{style:"currency",currency:p.moneda,currencyDisplay:"code"}).format(n/100); }
    var lines = ["Lánzate Studio — " + p.titulo,"","Diseño original a medida","",p.alcance,"","Implementación inicial: " + format(p.inicial_centavos),"Mantenimiento mensual: " + format(p.mensual_centavos),p.mantenimiento];
    if (p.adicionales) lines.push("","Adicionales: " + p.adicionales);
    if (p.plazo) lines.push("Plazo: " + p.plazo);
    if (p.vigencia) lines.push("Vigencia: " + p.vigencia.split("-").reverse().join("/"));
    if (p.condiciones) lines.push("","Condiciones: " + p.condiciones);
    if (navigator.clipboard) navigator.clipboard.writeText(lines.join("\n")).then(function () { notify("Presupuesto copiado. Revisalo antes de compartirlo."); }).catch(function () { window.prompt("Copiá el presupuesto:", lines.join("\n")); });
    else window.prompt("Copiá el presupuesto:", lines.join("\n"));
  });
  window.Lanzate.api("GET","/api/clientes/"+id).then(function(client){
    if(client.es_prospecto && client.brief_id){
      root.querySelector("[data-proposal-prospect]").hidden=false;
      root.querySelector("[data-proposal-brief]").href="briefs.html?brief="+encodeURIComponent(client.brief_id);
      // La ficha todavía no tiene contrato ni cobros: no mostrar controles inaplicables.
      ["[data-gc-360]","[data-gc-profile]"].forEach(function(selector){
        var section=document.querySelector(selector);if(section)section.hidden=true;
      });
    }
  }).catch(function(){});
  run("GET", undefined, null, "Propuestas actualizadas.");
})();
