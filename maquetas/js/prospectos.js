(function () {
  "use strict";

  var ESTADOS = { por_contactar: "Por contactar", contactado: "Contactado", respondio: "Respondió",
                  propuesta: "Propuesta enviada", cliente: "Cliente", descartado: "Descartado" };
  var ACCIONES = { email: "Email", whatsapp: "WhatsApp", linkedin: "LinkedIn", llamada: "Llamada",
                   reunion: "Reunión", propuesta: "Propuesta", nota: "Nota" };
  var ICONOS = { email: "envelope", whatsapp: "whatsapp", linkedin: "linkedin", llamada: "telephone",
                 reunion: "people", propuesta: "file-earmark-text", nota: "pencil" };
  var LINEAS = { studio: "Studio", negocios: "Negocios" };
  var CERRADOS = { cliente: true, descartado: true };

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var rowsEl = $("[data-pr-rows]"), statusEl = $("[data-pr-status]"), emptyEl = $("[data-pr-empty]"), kpisEl = $("[data-pr-kpis]");
  var search = $("[data-pr-search]"), lineaSel = $("[data-pr-linea]"), estadoSel = $("[data-pr-estado]");
  var formDialog = $("[data-pr-form-dialog]"), form = $("[data-pr-form]"), formError = $("[data-pr-form-error]");
  var histDialog = $("[data-pr-hist-dialog]"), actionForm = $("[data-pr-action-form]"), actionError = $("[data-pr-action-error]");
  var state = { list: [], editing: null, current: null };

  function api(method, path, body) {
    var opts = { method: method, credentials: "same-origin", cache: "no-store" };
    if (body !== undefined) { opts.headers = { "Content-Type": "application/json" }; opts.body = JSON.stringify(body); }
    return fetch(path, opts).then(function (r) {
      if (r.status === 401) {
        location.href = "/maquetas/login.html?volver=" + encodeURIComponent(location.pathname + location.search);
        throw new Error("La sesión terminó.");
      }
      return r.json().catch(function () { return {}; }).then(function (json) {
        if (!r.ok) throw new Error(json.error || "No se pudo completar el pedido.");
        return json;
      });
    });
  }
  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; });
  }
  function today() {
    var d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
    return d.toISOString().slice(0, 10);
  }
  function dateLabel(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || "");
    return m ? m[3] + "/" + m[2] + "/" + m[1] : "";
  }
  function overdue(p) { return p.fecha_proximo && p.fecha_proximo < today() && !CERRADOS[p.estado]; }
  function safeUrl(u) { return /^https?:\/\//i.test(u || "") ? u : ""; }
  function igUrl(v) { var h = String(v || "").replace(/^@/, "").replace(/^https?:\/\/(www\.)?instagram\.com\//i, "").replace(/\/.*$/, ""); return h ? "https://www.instagram.com/" + encodeURIComponent(h) : ""; }
  function waUrl(t) { var n = String(t || "").replace(/[^\d]/g, ""); return n.length >= 8 ? "https://wa.me/" + n : ""; }

  function setStatus(text, bad) { statusEl.textContent = text || ""; statusEl.classList.toggle("gc-danger", !!bad); }

  function load() {
    return api("GET", "/api/prospectos").then(function (data) {
      state.list = data.prospectos || [];
      renderKpis(data.resumen || {});
      render();
      setStatus("");
    }).catch(function (e) { setStatus(e.message, true); });
  }

  function renderKpis(r) {
    var e = r.estados || {};
    var items = [
      ["Por contactar", e.por_contactar || 0, "por_contactar"],
      ["Contactados", e.contactado || 0, "contactado"],
      ["Respondieron", e.respondio || 0, "respondio"],
      ["Con propuesta", e.propuesta || 0, "propuesta"],
      ["Clientes", e.cliente || 0, "cliente"],
      ["Seguimientos vencidos", r.vencidos || 0, "vencidos"]
    ];
    kpisEl.innerHTML = items.map(function (it) {
      return '<button type="button" class="pr-kpi' + (it[2] === "vencidos" && it[1] ? " is-alert" : "") + '" data-pr-kpi="' + it[2] + '">' +
        '<span class="pr-kpi-number">' + it[1] + '</span><span class="pr-kpi-label">' + esc(it[0]) + "</span></button>";
    }).join("");
  }

  function matches(p) {
    var q = search.value.trim().toLowerCase();
    var est = estadoSel.value;
    if (lineaSel.value && p.linea !== lineaSel.value) return false;
    if (est === "abiertos" && CERRADOS[p.estado]) return false;
    if (est === "vencidos" && !overdue(p)) return false;
    if (est && est !== "abiertos" && est !== "vencidos" && p.estado !== est) return false;
    if (!q) return true;
    return [p.nombre, p.rubro, p.contacto, p.email, p.notas, p.ubicacion, p.que_ofrecer].join(" ").toLowerCase().indexOf(q) >= 0;
  }

  function contactLinks(p) {
    var links = [];
    if (p.email) links.push('<a href="mailto:' + esc(p.email) + '" title="' + esc(p.email) + '" aria-label="Email a ' + esc(p.nombre) + '"><i class="bi bi-envelope" aria-hidden="true"></i></a>');
    if (waUrl(p.telefono)) links.push('<a href="' + esc(waUrl(p.telefono)) + '" target="_blank" rel="noopener" aria-label="WhatsApp de ' + esc(p.nombre) + '"><i class="bi bi-whatsapp" aria-hidden="true"></i></a>');
    if (igUrl(p.instagram)) links.push('<a href="' + esc(igUrl(p.instagram)) + '" target="_blank" rel="noopener" aria-label="Instagram de ' + esc(p.nombre) + '"><i class="bi bi-instagram" aria-hidden="true"></i></a>');
    if (safeUrl(p.linkedin)) links.push('<a href="' + esc(p.linkedin) + '" target="_blank" rel="noopener" aria-label="LinkedIn de ' + esc(p.nombre) + '"><i class="bi bi-linkedin" aria-hidden="true"></i></a>');
    if (safeUrl(p.sitio)) links.push('<a href="' + esc(p.sitio) + '" target="_blank" rel="noopener" aria-label="Sitio de ' + esc(p.nombre) + '"><i class="bi bi-globe2" aria-hidden="true"></i></a>');
    return (p.contacto ? '<span class="pr-person">' + esc(p.contacto) + "</span>" : "") + '<span class="pr-links">' + links.join("") + "</span>";
  }

  function render() {
    var rows = state.list.filter(matches);
    emptyEl.hidden = rows.length > 0;
    rowsEl.innerHTML = rows.map(function (p) {
      var late = overdue(p);
      var estadoOpts = Object.keys(ESTADOS).map(function (k) {
        return '<option value="' + k + '"' + (k === p.estado ? " selected" : "") + ">" + ESTADOS[k] + "</option>";
      }).join("");
      return "<tr data-id=\"" + p.id + "\">" +
        '<td><div class="pr-name"><span class="pr-line is-' + esc(p.linea) + '">' + esc(LINEAS[p.linea] || "") + "</span>" +
          (p.prioridad ? '<span class="pr-prio is-' + esc(p.prioridad) + '">' + esc(p.prioridad[0].toUpperCase() + p.prioridad.slice(1)) + "</span>" : "") + "</div>" +
          '<button class="pr-open" type="button" data-pr-hist>' + esc(p.nombre) + "</button>" +
          '<span class="gc-muted">' + esc([p.rubro, p.ubicacion].filter(Boolean).join(" · ")) + "</span>" +
          (p.que_ofrecer ? '<span class="pr-offer">' + esc(p.que_ofrecer) + "</span>" : "") + "</td>" +
        '<td><label class="visually-hidden" for="prE' + p.id + '">Estado de ' + esc(p.nombre) + "</label>" +
          '<select id="prE' + p.id + '" class="lb-input pr-estado is-' + esc(p.estado) + '" data-pr-set-estado>' + estadoOpts + "</select></td>" +
        "<td>" + (p.proximo_paso ? esc(p.proximo_paso) : '<span class="gc-muted">Sin definir</span>') +
          (p.fecha_proximo ? '<span class="pr-date' + (late ? " is-late" : "") + '">' + (late ? "Vencido · " : "") + dateLabel(p.fecha_proximo) + "</span>" : "") + "</td>" +
        "<td>" + (p.ultimo_contacto ? dateLabel(p.ultimo_contacto) : '<span class="gc-muted">Nunca</span>') +
          ((p.acciones || []).length ? '<span class="gc-muted">' + p.acciones.length + " acci" + (p.acciones.length === 1 ? "ón" : "ones") + "</span>" : "") + "</td>" +
        "<td>" + contactLinks(p) + "</td>" +
        '<td><div class="pr-row-actions"><button class="btn-nx btn-sm" type="button" data-pr-hist><i class="bi bi-plus-lg" aria-hidden="true"></i> Acción</button>' +
          (p.demo_cliente_id ? '<a class="lb-icon-btn" href="landings.html?tipo=demo&amp;cliente=' + encodeURIComponent(p.demo_cliente_id) +
            '" title="Ver su demo" aria-label="Ver la demo de ' + esc(p.nombre) + '"><i class="bi bi-eye" aria-hidden="true"></i></a>' : "") +
          (p.linea === "negocios" && !p.cliente_id && !p.demo_cliente_id ? '<a class="lb-icon-btn" href="constructor.html?' + esc(new URLSearchParams({ "demo-url": "1", url: p.sitio || p.instagram || "", nombre: p.nombre, prospecto: String(p.id) }).toString()) +
            '" title="Armar demo desde su web" aria-label="Armar demo de ' + esc(p.nombre) + '"><i class="bi bi-magic" aria-hidden="true"></i></a>' : "") +
          '<button class="lb-icon-btn" type="button" data-pr-edit aria-label="Editar ' + esc(p.nombre) + '"><i class="bi bi-pencil" aria-hidden="true"></i></button></div></td>' +
        "</tr>";
    }).join("");
    if (!state.list.length) setStatus("Todavía no hay posibles clientes. Sumá el primero o esperá la búsqueda de los miércoles.");
  }

  function byId(id) { return state.list.find(function (p) { return p.id === id; }); }
  function replace(row) {
    var i = state.list.findIndex(function (p) { return p.id === row.id; });
    if (i >= 0) state.list[i] = row; else state.list.push(row);
  }
  function refreshKpis() {
    var e = {}, late = 0;
    state.list.forEach(function (p) { e[p.estado] = (e[p.estado] || 0) + 1; if (overdue(p)) late++; });
    renderKpis({ estados: e, vencidos: late });
  }

  /* Alta y edición */
  function openForm(p) {
    state.editing = p || null;
    form.reset();
    formError.textContent = "";
    $("[data-pr-form-title]").textContent = p ? "Editar «" + p.nombre + "»" : "Nuevo posible cliente";
    $("[data-pr-delete]", form).hidden = !p;
    if (p) Array.prototype.forEach.call(form.elements, function (el) { if (el.name && p[el.name] != null) el.value = p[el.name]; });
    else if (lineaSel.value) form.elements.linea.value = lineaSel.value;
    formDialog.showModal();
    form.elements.nombre.focus();
  }
  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var body = {};
    Array.prototype.forEach.call(form.elements, function (el) { if (el.name) body[el.name] = el.value; });
    var p = state.editing;
    if (p) body.actualizado = p.actualizado;
    formError.textContent = "";
    api(p ? "PUT" : "POST", p ? "/api/prospectos/" + p.id : "/api/prospectos", body).then(function (row) {
      replace(row); refreshKpis(); render(); formDialog.close();
      setStatus(p ? "Guardado." : "«" + row.nombre + "» quedó en la lista.");
    }).catch(function (e) { formError.textContent = e.message; });
  });
  $("[data-pr-delete]", form).addEventListener("click", function () {
    var p = state.editing;
    if (!p || !confirm("¿Eliminar a «" + p.nombre + "» de posibles clientes? Se borra también su historial.")) return;
    api("DELETE", "/api/prospectos/" + p.id).then(function () {
      state.list = state.list.filter(function (x) { return x.id !== p.id; });
      refreshKpis(); render(); formDialog.close(); setStatus("Eliminado.");
    }).catch(function (e) { formError.textContent = e.message; });
  });

  /* Historial y acciones */
  function renderHistory(p) {
    $("[data-pr-hist-kicker]").textContent = [LINEAS[p.linea], ESTADOS[p.estado]].filter(Boolean).join(" · ");
    $("[data-pr-hist-title]").textContent = p.nombre;
    var items = p.acciones || [];
    $("[data-pr-timeline]").innerHTML = items.length ? items.map(function (a) {
      return '<li><span class="pr-tl-icon"><i class="bi bi-' + (ICONOS[a.tipo] || "dot") + '" aria-hidden="true"></i></span>' +
        '<div><p class="pr-tl-meta"><strong>' + esc(ACCIONES[a.tipo] || a.tipo) + "</strong> · " + dateLabel(a.fecha) + "</p>" +
        '<p class="pr-tl-text">' + esc(a.texto) + "</p></div></li>";
    }).join("") : '<li class="pr-tl-empty">Todavía no registraste ninguna acción.</li>';
    var converted = !!p.cliente_id;
    $("[data-pr-convert]").hidden = converted;
    $("[data-pr-convert-note]").innerHTML = converted
      ? 'Ya está en Clientes. <a href="cliente.html?id=' + encodeURIComponent(p.cliente_id) + '">Ver ficha</a>'
      : "¿Ya te contrató? Pasalo a Clientes con los datos que tenés.";
  }
  function openHistory(p) {
    state.current = p;
    actionForm.reset();
    actionError.textContent = "";
    actionForm.elements.fecha.value = today();
    renderHistory(p);
    histDialog.showModal();
    actionForm.elements.texto.focus();
  }
  actionForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var p = state.current;
    var f = actionForm.elements;
    var body = { tipo: f.tipo.value, fecha: f.fecha.value, texto: f.texto.value };
    if (f.proximo_paso.value || f.fecha_proximo.value) { body.proximo_paso = f.proximo_paso.value; body.fecha_proximo = f.fecha_proximo.value; }
    actionError.textContent = "";
    api("POST", "/api/prospectos/" + p.id + "/acciones", body).then(function (row) {
      replace(row); state.current = row; refreshKpis(); render(); renderHistory(row);
      actionForm.reset(); f.fecha.value = today();
      setStatus("Acción registrada con «" + row.nombre + "».");
    }).catch(function (e) { actionError.textContent = e.message; });
  });
  $("[data-pr-convert]").addEventListener("click", function () {
    var p = state.current;
    if (!p || !confirm("¿Pasar «" + p.nombre + "» a Clientes? Se crea su ficha con los datos que tenés acá.")) return;
    api("POST", "/api/prospectos/" + p.id + "/convertir").then(function (out) {
      replace(out.prospecto); state.current = out.prospecto; refreshKpis(); render(); renderHistory(out.prospecto);
      setStatus("«" + out.prospecto.nombre + "» ya está en Clientes.");
    }).catch(function (e) { actionError.textContent = e.message; });
  });

  /* Eventos de la tabla */
  rowsEl.addEventListener("click", function (ev) {
    var tr = ev.target.closest("tr[data-id]");
    if (!tr) return;
    var p = byId(+tr.getAttribute("data-id"));
    if (ev.target.closest("[data-pr-hist]")) openHistory(p);
    else if (ev.target.closest("[data-pr-edit]")) openForm(p);
  });
  rowsEl.addEventListener("change", function (ev) {
    var sel = ev.target.closest("[data-pr-set-estado]");
    if (!sel) return;
    var p = byId(+sel.closest("tr").getAttribute("data-id"));
    var before = p.estado;
    api("PUT", "/api/prospectos/" + p.id, { estado: sel.value, actualizado: p.actualizado }).then(function (row) {
      replace(row); refreshKpis(); render(); setStatus("«" + row.nombre + "»: " + ESTADOS[row.estado] + ".");
    }).catch(function (e) { sel.value = before; setStatus(e.message, true); });
  });
  kpisEl.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-pr-kpi]");
    if (!b) return;
    estadoSel.value = b.getAttribute("data-pr-kpi");
    render();
  });
  document.querySelectorAll("[data-pr-close]").forEach(function (b) {
    b.addEventListener("click", function () { b.closest("dialog").close(); });
  });
  $("[data-pr-new]").addEventListener("click", function () { openForm(null); });
  [search, lineaSel, estadoSel].forEach(function (el) { el.addEventListener("input", render); });

  load();
})();
