/* Demo desde una URL, sin IA.
   Lee la web, el Instagram o un texto pegado de un comercio (POST /api/demo/leer), detecta el rubro por
   palabras clave entre las plantillas, crea el cliente demo (POST /api/demo/armar) y arma el borrador
   con la plantilla del rubro y los datos reales. Lo inventado por la plantilla que no puede quedar en una
   demo de un comercio real (reseñas, cifras, precios, equipo, fechas) se quita; lo sugerido se lista para revisar. */
(function (root) {
  "use strict";

  /* Secciones que muestran datos inventados: testimonios, cifras, logos de clientes, equipo con nombres, precios y fechas. */
  var FAKE_SECTIONS = /^(casos-exito|resenas-google|cifras|marcas|equipo|lista-precios|agenda|antes-despues|linea-tiempo|video-destacado)-/;
  var SERVICE_SECTIONS = /^(servicios-productos|productos|beneficios)-/;
  var NUMBERS = /\d|\$|USD|★/;
  var GENERIC_ACTION = "Consultanos";
  var GENERIC_ANSWER = "Consultanos y te contamos los detalles.";

  function lower(text) { return String(text || "").toLowerCase(); }

  function count(regex, text) {
    var global = new RegExp(regex.source, regex.flags.indexOf("g") === -1 ? regex.flags + "g" : regex.flags);
    var found = text.match(global);
    return found ? found.length : 0;
  }

  /* Puntúa cada rubro con su expresión `match`. El nombre del comercio pesa doble; «servicios» es tan
     general que pesa la mitad. Es «seguro» solo si gana con claridad; si no, se pide elegir. */
  function detectRubro(profile, categories) {
    var name = lower(profile && profile.nombre);
    var text = lower(profile && profile.texto_rubro) + " " + lower(profile && (profile.servicios || []).join(" "));
    var scores = categories.map(function (category) {
      var score = count(category.match, text) + 2 * count(category.match, name);
      if (category.id === "servicios") score = score / 2;
      return { id: category.id, nombre: category.name, puntaje: score };
    }).filter(function (entry) { return entry.puntaje > 0; })
      .sort(function (a, b) { return b.puntaje - a.puntaje; });
    var top = scores[0];
    var second = scores[1];
    return {
      categoria: top ? top.id : "",
      seguro: !!top && top.puntaje >= 2 && (!second || top.puntaje > second.puntaje * 1.5),
      candidatos: scores.slice(0, 3)
    };
  }

  /* Elige la plantilla del rubro que mejor se lleva con lo que hay: con servicios, una que tenga sección de servicios. */
  function pickTemplate(category, profile) {
    var templates = category.templates;
    if (profile && (profile.servicios || []).length >= 2) {
      var index = templates.findIndex(function (t) {
        return t.sections.some(function (s) { return SERVICE_SECTIONS.test(s.m); });
      });
      if (index !== -1) return index;
    }
    return 0;
  }

  function firstSentence(text, max) {
    text = String(text || "").trim();
    if (text.length <= max) return text;
    var cut = text.slice(0, max);
    var end = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("! "), cut.lastIndexOf("? "));
    return end > 40 ? cut.slice(0, end + 1) : cut.replace(/\s+\S*$/, "") + "…";
  }

  function clean(value) { return NUMBERS.test(value || "") ? "" : value; }

  function cleanItem(item) {
    var parts = String(item || "").split("|");
    if (NUMBERS.test(parts[0])) return null;                  // «Urgencias 24 h», «Depto. 3 ambientes»
    if (NUMBERS.test(parts[1] || "")) parts[1] = GENERIC_ANSWER;
    if (parts.length > 2 && NUMBERS.test(parts[2])) parts[2] = ""; // fechas inventadas
    return parts.slice(0, 3).join("|");                       // sin precio (parte 4)
  }

  var Rubros = typeof module !== "undefined" && module.exports ? require("./rubros.js") : root.LanzateRubros;

  function cleanSection(section) {
    if (NUMBERS.test(section.title || "")) section.title = section.nav || "";
    if (section.lead && NUMBERS.test(section.lead)) delete section.lead;
    if (section.body) section.body = section.body.filter(function (p) { return !NUMBERS.test(p); });
    if (section.bullets) section.bullets = section.bullets.filter(function (b) { return !NUMBERS.test(b); });
    if (section.items) section.items = section.items.map(cleanItem).filter(function (item) { return item !== null; });
    if (section.services) section.services = section.services.filter(function (s) { return !NUMBERS.test(s); });
    return section;
  }

  /* Copia la plantilla (para el estilo: navegación, portada, footer, letra y variantes) y arma las secciones
     según las reglas del rubro y los datos reales. Devuelve { choice, revisar, quitado, estructura }. */
  function demoChoice(template, profile, categoryId) {
    var choice = JSON.parse(JSON.stringify(template));
    var revisar = [];
    var quitado = [];
    var services = (profile.servicios || []).filter(Boolean).slice(0, 6);
    var plan = Rubros.plan(categoryId || "servicios", template, profile);
    choice.name = profile.nombre || choice.name;

    if (profile.descripcion) choice.lead = firstSentence(profile.descripcion, 170);
    else {
      choice.lead = clean(choice.lead) || "Conocé lo que hacemos y escribinos para consultar.";
      revisar.push("Bajada de la portada: texto de la plantilla.");
    }
    if (NUMBERS.test(choice.title)) choice.title = profile.nombre;
    revisar.push("Título de la portada («" + choice.title.replace(/\*/g, "") + "»): sugerido por la plantilla.");
    if (choice.hero === "datos") choice.hero = "media";   // la portada con cifras mostraría números inventados
    choice.closing = clean(choice.closing) || "¿Hablamos?";
    var before = (choice.highlights || []).length;
    choice.highlights = (choice.highlights || []).filter(function (h) { return !NUMBERS.test(h); });
    if (before > choice.highlights.length) quitado.push("Destacados de la portada con cifras.");
    if (choice.highlights.length) revisar.push("Destacados de la portada: sugeridos por la plantilla.");
    delete choice.people;
    delete choice.quotes;
    delete choice.orgs;

    choice.sections = plan.secciones.map(function (entry) {
      var g = entry.grupo;
      var meta = Rubros.MODULOS[g] || {};
      var section = entry.seccion ? cleanSection(JSON.parse(JSON.stringify(entry.seccion))) :
        { m: g + "-media", nav: meta.nombre, title: Rubros.TITULOS[g] || meta.nombre || "" };
      var label = section.nav || meta.nombre || g;
      if (meta.tipo === "oferta") {
        section.nav = plan.ofertaNombre;
        label = plan.ofertaNombre;
        if (services.length >= 2) {
          section.items = services.map(function (name) { return name + "|" + GENERIC_ANSWER; });
          section.bullets = services.slice();
          revisar.push("«" + label + "»: nombres tomados de la fuente; las descripciones son genéricas.");
        } else revisar.push("«" + label + "»: textos de ejemplo. Completá con los servicios reales.");
        if (meta.nota) revisar.push(meta.nota);
      } else if (!entry.seccion) {
        if (g === "proceso") section.items = plan.proceso.slice();
        if (g === "preguntas-frecuentes") section.items = plan.preguntas.slice();
        if (g === "beneficios") section.items = plan.beneficios.slice();
        if (g === "quienes-somos" && profile.descripcion) section.lead = firstSentence(profile.descripcion, 220);
        if (g === "llamado") section.title = choice.closing;
        revisar.push("«" + label + "»: textos sugeridos para el objetivo «" + plan.objetivoNombre.toLowerCase() + "».");
      } else {
        revisar.push("«" + String(label).replace(/\*/g, "") + "»: textos de ejemplo de la plantilla.");
      }
      if (section.services) section.services = services.length ? services.slice(0, 4) : section.services;
      if (g === "reserva-turno" && !section.services && services.length) section.services = services.slice(0, 4);
      if (meta.nota && meta.tipo !== "oferta") revisar.push(meta.nota);
      return section;
    });
    plan.omitidas.forEach(function (o) { quitado.push(o.motivo); });
    choice.target = plan.destino;
    choice.action = plan.accion;
    revisar.push("Fotos: son de la plantilla. Reemplazalas por las del comercio antes de mostrar la demo.");
    return {
      choice: choice, revisar: revisar, quitado: quitado,
      estructura: { objetivo: plan.objetivoNombre, accion: plan.accion,
        secciones: choice.sections.map(function (s) { var g = Rubros.group(s.m); return s.nav || (Rubros.MODULOS[g] || {}).nombre || g; }) }
    };
  }

  var api = { detectRubro: detectRubro, pickTemplate: pickTemplate, demoChoice: demoChoice, FAKE_SECTIONS: FAKE_SECTIONS };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; return; }
  root.LanzateDemoUrl = api;

  /* --- Interfaz (solo en el constructor) --- */
  var params = new URLSearchParams(location.search);
  var request = params.get("demo-url") ? {
    url: params.get("url") || "", nombre: params.get("nombre") || "", prospecto: Number(params.get("prospecto")) || null
  } : null;

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === "text") node.textContent = attrs[key];
      else if (key === "class") node.className = attrs[key];
      else node.setAttribute(key, attrs[key]);
    });
    (children || []).forEach(function (child) { if (child) node.appendChild(child); });
    return node;
  }

  var FIELDS = [["nombre", "Nombre del comercio"], ["telefono", "Teléfono"], ["whatsapp", "WhatsApp"], ["email", "Email"],
    ["direccion", "Dirección"], ["horario", "Horario"], ["instagram", "Instagram"], ["facebook", "Facebook"]];

  function setup(C) {
    var categories = C.categories;
    var dialog = el("dialog", { class: "lb-dialog lb-ia-dialog lb-demo-url", "aria-labelledby": "lbDemoUrlTitle" });
    dialog.innerHTML = '<form data-step="leer"><div class="lb-dialog-head"><div><h2 id="lbDemoUrlTitle">Demo desde una web</h2>' +
      '<p>Pegá la web o el Instagram del comercio, o un texto con sus datos. Sin IA: tomamos lo que la página muestra y lo ponemos en la plantilla de su rubro.</p></div>' +
      '<button class="lb-dialog-close" type="button" data-close aria-label="Cerrar"><i class="bi bi-x-lg"></i></button></div>' +
      '<label class="lb-label" for="lbDemoUrl">Web o Instagram</label><input class="lb-input" id="lbDemoUrl" name="url" type="text" inputmode="url" placeholder="https://www.comercio.com.ar" autocomplete="off">' +
      '<label class="lb-label lb-label-gap" for="lbDemoText">Texto (opcional)</label><textarea class="lb-input" id="lbDemoText" name="texto" rows="4" maxlength="20000" placeholder="Biografía de Instagram, datos de Google Maps, lista de servicios…"></textarea>' +
      '<p class="lb-msg" role="status" aria-live="polite" data-msg></p><div class="lb-ia-foot"><button class="btn-nx btn-sm" type="submit"><i class="bi bi-search"></i> Leer datos</button></div></form>' +
      '<form data-step="armar" hidden><div class="lb-dialog-head"><div><h2>Revisá los datos</h2><p>Corregí lo que haga falta. Debajo de cada dato figura de dónde salió.</p></div>' +
      '<button class="lb-dialog-close" type="button" data-close aria-label="Cerrar"><i class="bi bi-x-lg"></i></button></div>' +
      '<ul class="lb-demo-warn" data-warn></ul><div class="lb-demo-grid" data-fields></div>' +
      '<label class="lb-label lb-label-gap" for="lbDemoRubro">Rubro</label><select class="lb-input" id="lbDemoRubro" name="rubro"></select><small class="lb-demo-src" data-rubro-note></small>' +
      '<label class="lb-label lb-label-gap" for="lbDemoTpl">Plantilla</label><select class="lb-input" id="lbDemoTpl" name="plantilla"></select><p class="lb-label lb-label-gap" id="lbDemoDir">Dirección creativa</p><div class="lb-directions" role="radiogroup" aria-labelledby="lbDemoDir" data-directions></div>' +
      '<p class="lb-demo-structure" data-structure aria-live="polite"></p>' +
      '<label class="lb-label lb-label-gap" for="lbDemoServ">Servicios o productos (uno por línea)</label><textarea class="lb-input" id="lbDemoServ" name="servicios" rows="4"></textarea><small class="lb-demo-src" data-serv-src></small>' +
      '<div data-brand></div><p class="lb-msg" role="status" aria-live="polite" data-msg></p>' +
      '<div class="lb-ia-foot"><button class="btn-nx-outline btn-sm" type="button" data-back>Volver</button> <button class="btn-nx btn-sm" type="submit"><i class="bi bi-magic"></i> Armar demo</button></div></form>';
    document.body.appendChild(dialog);
    var readForm = dialog.querySelector('[data-step="leer"]');
    var buildForm = dialog.querySelector('[data-step="armar"]');
    var profile = null;
    var detected = null;
    var created = null;

    dialog.querySelectorAll("[data-close]").forEach(function (b) { b.onclick = function () { dialog.close(); }; });
    dialog.querySelector("[data-back]").onclick = function () { buildForm.hidden = true; readForm.hidden = false; };

    function busy(form, on, text) {
      form.querySelector('[type="submit"]').disabled = on;
      form.querySelector("[data-msg]").textContent = text || "";
    }

    readForm.onsubmit = function (event) {
      event.preventDefault();
      var body = { url: readForm.elements.url.value.trim(), texto: readForm.elements.texto.value.trim() };
      if (/^@[\w.]{2,30}$/.test(body.url)) body.url = "https://www.instagram.com/" + body.url.slice(1) + "/";
      if (!body.url && !body.texto) { busy(readForm, false, "Pegá una dirección o un texto."); return; }
      busy(readForm, true, "Leyendo…");
      C.api("POST", "/api/demo/leer", body).then(function (data) {
        busy(readForm, false);
        profile = data;
        created = null;
        if (request && request.nombre && !profile.nombre) profile.nombre = request.nombre;
        showProfile();
      }).catch(function (err) { busy(readForm, false, err.message); });
    };

    function renderTemplates() {
      var category = categories.find(function (c) { return c.id === buildForm.elements.rubro.value; });
      var select = buildForm.elements.plantilla;
      select.replaceChildren();
      category.templates.forEach(function (t, i) { select.add(new Option(t.name, String(i))); });
      select.value = String(pickTemplate(category, profile));
    }

    function edits() {
      var f = buildForm.elements;
      var edited = Object.assign({}, profile);
      FIELDS.forEach(function (field) { if (f[field[0]]) edited[field[0]] = f[field[0]].value.trim(); });
      edited.servicios = f.servicios.value.split("\n").map(function (s) { return s.trim(); }).filter(Boolean);
      return edited;
    }
    function renderStructure() {
      var box = dialog.querySelector("[data-structure]");
      var category = categories.find(function (c) { return c.id === buildForm.elements.rubro.value; });
      if (!category) { box.textContent = ""; return; }
      var result = demoChoice(category.templates[Number(buildForm.elements.plantilla.value) || 0], edits(), category.id);
      box.replaceChildren(
        el("b", { text: "Objetivo: " + result.estructura.objetivo + "." }),
        document.createTextNode(" Botón principal: «" + result.estructura.accion + "». Secciones: " + result.estructura.secciones.join(" · ") + "."),
        result.quitado.length ? el("span", { class: "lb-demo-src", text: "No se incluye: " + result.quitado.join(" ") }) : null
      );
    }

    /* Tres direcciones creativas: otra plantilla del rubro y otro uso del color en cada una. */
    var DIRECTIONS = [
      { name: "Clara", hint: "Fondo blanco, bandas suaves", ambiente: "claro", ritmo: "alternado" },
      { name: "Cálida", hint: "Crema y arena", ambiente: "calido", ritmo: "alternado" },
      { name: "Intensa", hint: "Mucho color de la marca", ambiente: "marca", ritmo: "contraste" }
    ];
    var direction = 0;
    function brandColor() {
      var f = buildForm.elements;
      return (!f.usar_colores || f.usar_colores.checked) && (profile.colores || [])[0] || "#5a3df2";
    }
    function renderDirections() {
      var box = dialog.querySelector("[data-directions]");
      var category = categories.find(function (c) { return c.id === buildForm.elements.rubro.value; });
      box.replaceChildren();
      if (!category) return;
      var base = pickTemplate(category, profile);
      var color = brandColor();
      DIRECTIONS.forEach(function (d, index) {
        var tpl = (base + index) % category.templates.length;
        var page = { claro: "#ffffff", calido: "#fbf8f3", marca: "#ffffff" }[d.ambiente];
        var band = { claro: "#f1f0f4", calido: "#f3ebdf", marca: color }[d.ambiente];
        var button = el("button", { type: "button", class: "lb-direction", role: "radio", "aria-checked": String(index === direction) }, [
          el("span", { class: "lb-direction-mini", "aria-hidden": "true", style: "background:" + page }, [
            el("i", { style: "background:" + color }), el("b", { style: "background:" + band })
          ]),
          el("strong", { text: d.name }),
          el("small", { text: category.templates[tpl].name + " · " + d.hint })
        ]);
        button.onclick = function () {
          direction = index;
          buildForm.elements.plantilla.value = String(tpl);
          renderDirections();
          renderStructure();
        };
        box.appendChild(button);
        if (index === direction) buildForm.elements.plantilla.value = String(tpl);
      });
    }

    function showProfile() {
      var warn = dialog.querySelector("[data-warn]");
      warn.replaceChildren.apply(warn, (profile.avisos || []).map(function (text) { return el("li", { text: text }); }));
      var fields = dialog.querySelector("[data-fields]");
      fields.replaceChildren();
      FIELDS.forEach(function (f) {
        var id = "lbDemo-" + f[0];
        var src = profile.fuentes && profile.fuentes[f[0]];
        fields.appendChild(el("div", { class: "lb-demo-field" }, [
          el("label", { class: "lb-label", for: id, text: f[1] }),
          el("input", { class: "lb-input", id: id, name: f[0], type: "text", autocomplete: "off", maxlength: "300" }),
          el("small", { class: "lb-demo-src", text: src ? "Fuente: " + src : "No encontrado" })
        ]));
        fields.querySelector("#" + id).value = profile[f[0]] || "";
      });
      buildForm.elements.nombre.required = true;

      detected = detectRubro(profile, categories);
      var rubro = buildForm.elements.rubro;
      rubro.replaceChildren(new Option("Elegí el rubro", ""));
      categories.forEach(function (c) { rubro.add(new Option(c.name, c.id)); });
      rubro.value = detected.seguro ? detected.categoria : "";
      rubro.required = true;
      var note = dialog.querySelector("[data-rubro-note]");
      note.textContent = detected.seguro ? "Detectado por palabras de la web. Cambialo si no corresponde." :
        detected.candidatos.length ? "No estamos seguros. Opciones posibles: " + detected.candidatos.map(function (c) { return c.nombre; }).join(", ") + "." :
        "No encontramos palabras del rubro: elegilo vos.";
      direction = 0;
      rubro.onchange = function () { if (rubro.value) renderTemplates(); direction = 0; renderDirections(); renderStructure(); };
      buildForm.elements.plantilla.onchange = renderStructure;
      buildForm.oninput = function (event) { if (/^(direccion|telefono|whatsapp|email|servicios)$/.test(event.target.name)) renderStructure(); };
      if (rubro.value) renderTemplates(); else buildForm.elements.plantilla.replaceChildren(new Option("Primero elegí el rubro", ""));

      buildForm.elements.servicios.value = (profile.servicios || []).join("\n");
      renderDirections();
      renderStructure();
      dialog.querySelector("[data-serv-src]").textContent = profile.fuentes && profile.fuentes.servicios ? "Fuente: " + profile.fuentes.servicios + ". Borrá lo que no sea un servicio." : "No encontrados. Podés escribirlos.";

      var brand = dialog.querySelector("[data-brand]");
      brand.replaceChildren();
      if ((profile.colores || []).length) {
        var swatches = el("span", { class: "lb-demo-swatches" }, profile.colores.map(function (c) { return el("span", { class: "lb-demo-swatch", style: "background:" + c, title: c }); }));
        brand.appendChild(el("label", { class: "lb-demo-check" }, [el("input", { type: "checkbox", name: "usar_colores", checked: "" }), document.createTextNode(" Usar sus colores "), swatches]));
        brand.appendChild(el("small", { class: "lb-demo-src", text: "Fuente: " + (profile.fuentes.colores || "web") }));
      }
      if (profile.logo) {
        brand.appendChild(el("label", { class: "lb-demo-check" }, [el("input", { type: "checkbox", name: "usar_logo", checked: "" }), document.createTextNode(" Usar su logo "),
          el("img", { class: "lb-demo-logo", src: profile.logo, alt: "", referrerpolicy: "no-referrer", loading: "lazy" })]));
        brand.appendChild(el("small", { class: "lb-demo-src", text: "Fuente: " + profile.fuentes.logo }));
      }
      readForm.hidden = true;
      buildForm.hidden = false;
      buildForm.elements.nombre.focus();
    }

    buildForm.onsubmit = function (event) {
      event.preventDefault();
      var f = buildForm.elements;
      var category = categories.find(function (c) { return c.id === f.rubro.value; });
      if (!category) { busy(buildForm, false, "Elegí el rubro."); return; }
      var edited = edits();
      var result = demoChoice(category.templates[Number(f.plantilla.value) || 0], edited, category.id);
      var payload = Object.assign({}, edited, {
        rubro: category.name, colores: f.usar_colores && f.usar_colores.checked ? profile.colores : [],
        usar_logo: !!(f.usar_logo && f.usar_logo.checked), prospecto_id: request && request.prospecto
      });
      busy(buildForm, true, "Creando el cliente demo…");
      // Si el armado falló después de crear el cliente, el reintento usa el mismo cliente en vez de duplicarlo.
      var reuse = created && created.nombre === edited.nombre ? Promise.resolve(created) : C.api("POST", "/api/demo/armar", payload);
      reuse.then(function (client) {
        created = client;
        var look = DIRECTIONS[direction];
        return C.applyDemo(result.choice, client.id, { name: look.name, ambiente: look.ambiente, ritmo: look.ritmo }).then(function () {
          dialog.close();
          if (!C.saved()) return; // el constructor ya mostró por qué no se pudo guardar
          var text = "Demo armada y guardada en Mis demos para «" + client.nombre + "». Revisá antes de mostrarla: " + result.revisar.join(" ") +
            (result.quitado.length ? " Se quitaron secciones con datos inventados: " + result.quitado.join(", ") + "." : "") +
            "";
          C.say(text, "ok");
        });
      }).catch(function (err) { busy(buildForm, false, err.message); });
    };

    function open() {
      readForm.hidden = false;
      buildForm.hidden = true;
      if (request && request.url) readForm.elements.url.value = request.url;
      dialog.showModal();
      readForm.elements.url.focus();
    }
    var button = document.querySelector("[data-demo-url-open]");
    if (button) { button.disabled = false; button.onclick = open; }
    if (request) open();
  }

  document.addEventListener("lanzate:constructor-ready", function (event) { setup(event.detail); });
})(typeof window !== "undefined" ? window : this);
