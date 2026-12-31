(function () {
  "use strict";
  var root = document.querySelector("[data-hosting]");
  if (!root || !window.Lanzate) return;
  var clientId = Number(new URLSearchParams(location.search).get("id"));
  var endpoint = "/api/clientes/" + clientId + "/alojamientos";
  var select = root.querySelector("[data-hosting-web]"), form = root.querySelector("[data-hosting-form]");
  var msg = root.querySelector("[data-hosting-msg]"), content = root.querySelector("[data-hosting-content]");
  var summary = root.querySelector("[data-hosting-summary]"), refresh = root.querySelector("[data-hosting-refresh]");
  var link = root.querySelector("[data-hosting-link]"), submit = form.querySelector("[type=submit]");
  var state = null, item = null, busy = false;
  var textFields = ["estado","proveedor","titular","otro_proveedor","dominio","url_publica","renovacion_dominio","renovacion_hosting","fecha_publicacion"];
  var defaults = {estado:"sin_configurar",proveedor:"sin_definir",titular:"sin_definir"};
  function notify(text, error) { msg.textContent = text; msg.classList.toggle("is-error", !!error); }
  function controls() {
    var external = form.elements.estado.value === "publicada_externa";
    var other = form.elements.proveedor.value === "otro";
    root.querySelector("[data-hosting-other]").hidden = !other;
    form.elements.otro_proveedor.required = other;
    root.querySelector("[data-hosting-confirm]").hidden = !external;
    form.elements.confirmado.required = external;
    form.elements.dominio.required = external;
    form.elements.url_publica.required = external;
    form.elements.fecha_publicacion.required = external;
    var update = external && item && item.manual_html && item.registro.revision_publicada != null && item.actualizacion_pendiente;
    root.querySelector("[data-hosting-update]").hidden = !update;
    if (!update) form.elements.actualizar_revision.checked = false;
    if (!external) form.elements.confirmado.checked = false;
    submit.disabled = busy || !item;
    refresh.disabled = busy;
    select.disabled = busy;
  }
  function show() {
    item = state.webs.find(function (web) {return String(web.landing_id) === select.value;}) || null;
    content.hidden = !item;
    if (!item) { notify("Todavía no hay webs para registrar."); return; }
    var rec = item.registro;
    textFields.forEach(function (key) {form.elements[key].value = rec[key] || defaults[key] || "";});
    form.elements.confirmado.checked = false;
    form.elements.actualizar_revision.checked = false;
    var parts = [];
    if (item.publicada_constructor) parts.push("Publicada en el constructor de Lánzate.");
    if (rec.estado === "publicada_externa") parts.push("Publicación externa registrada manualmente.");
    if (item.manual_html) {
      if (item.actualizacion_pendiente) parts.push("Hay cambios posteriores a la versión externa registrada.");
      else if (item.aprobada_actual) parts.push("La revisión actual está aprobada.");
      else parts.push("La revisión actual no está aprobada.");
    }
    summary.textContent = parts.join(" ") || "Todavía no hay una publicación registrada.";
    link.hidden = !rec.url_publica || !/^https:\/\//i.test(rec.url_publica);
    if (!link.hidden) link.href = rec.url_publica; else link.removeAttribute("href");
    controls();
  }
  function apply(data, chosen) {
    state = data;
    select.replaceChildren();
    data.webs.forEach(function (web) {
      var opt = document.createElement("option"); opt.value = String(web.landing_id); opt.textContent = web.nombre; select.appendChild(opt);
    });
    if (data.webs.some(function (web) {return String(web.landing_id) === String(chosen);})) select.value = String(chosen);
    show();
  }
  function loadData() {
    if (busy) return;
    busy = true; controls(); notify("Actualizando alojamientos…");
    window.Lanzate.api("GET", endpoint).then(function (data) { apply(data, select.value); if (item) notify("Datos actualizados."); })
      .catch(function (err) { state = null; item = null; content.hidden = true; notify(err.message,true); })
      .finally(function () {busy=false;controls();});
  }
  select.addEventListener("change", show);
  refresh.addEventListener("click", loadData);
  form.elements.estado.addEventListener("change", controls);
  form.elements.proveedor.addEventListener("change", controls);
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (busy || !item || !state) return;
    var body = {landing_id:item.landing_id,revision:state.revision,revision_publicar:item.revision_actual,
      confirmado:form.elements.confirmado.checked,actualizar_revision:form.elements.actualizar_revision.checked};
    textFields.forEach(function (key) {body[key]=form.elements[key].value.trim();});
    busy=true; controls();notify("Guardando alojamiento…");
    window.Lanzate.api("PUT",endpoint,body).then(function (data) {
      apply(data,body.landing_id);notify("Registro guardado. No se modificó el alojamiento real.");
      var button = document.querySelector("[data-gc-360-refresh]"); if (button && button.getClientRects().length) button.click();
    }).catch(function (err) {notify(err.message,true);}).finally(function () {busy=false;controls();});
  });
  loadData();
})();
