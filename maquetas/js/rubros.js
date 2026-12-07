/* Reglas por rubro y datos de los módulos (Sprint 2).
   Deciden qué secciones lleva una landing, en qué orden y con qué botón principal, según el objetivo del
   negocio y los datos reales que hay. Así dos rubros no reciben la misma estructura con otros textos.
   Las usa el armado de demos (demo-url.js); se pueden sumar al constructor más adelante. */
(function (root) {
  "use strict";

  /* Qué es cada módulo: objetivo, qué datos reales necesita y si muestra contenido que habría que inventar. */
  var MODULOS = {
    "navegacion": { tipo: "estructura" },
    "hero-full-imagen": { tipo: "estructura" },
    "footer": { tipo: "estructura" },
    "whatsapp": { tipo: "estructura", necesita: ["contacto"] },
    "servicios-productos": { tipo: "oferta", nombre: "Servicios" },
    "productos": { tipo: "oferta", nombre: "Productos", nota: "Sin precios hasta que el comercio los confirme." },
    "beneficios": { tipo: "confianza", nombre: "Por qué elegirnos" },
    "quienes-somos": { tipo: "confianza", nombre: "Nosotros" },
    "proceso": { tipo: "informacion", nombre: "Cómo trabajamos" },
    "preguntas-frecuentes": { tipo: "informacion", nombre: "Preguntas" },
    "donde-nos-encontramos": { tipo: "conversion", nombre: "Dónde estamos", necesita: ["direccion"] },
    "contacto": { tipo: "conversion", nombre: "Contacto", necesita: ["contacto"] },
    "reserva-turno": { tipo: "conversion", nombre: "Turnos" },
    "llamado": { tipo: "conversion", nombre: "Cierre" },
    "galeria-imagenes": { tipo: "contenido", nombre: "Fotos", nota: "Las fotos son de la plantilla." },
    "carrusel-imagenes": { tipo: "contenido", nombre: "Fotos", nota: "Las fotos son de la plantilla." },
    "imagen-texto": { tipo: "contenido", nombre: "Destacado" },
    "video-destacado": { tipo: "contenido", inventa: "Necesita un video del comercio." },
    "casos-exito": { tipo: "confianza", inventa: "Testimonios: solo con testimonios reales." },
    "resenas-google": { tipo: "confianza", inventa: "Reseñas: solo con reseñas reales." },
    "cifras": { tipo: "confianza", inventa: "Cifras: solo con números reales del comercio." },
    "marcas": { tipo: "confianza", inventa: "Marcas o clientes: solo con nombres reales." },
    "equipo": { tipo: "confianza", inventa: "Equipo: solo con las personas reales." },
    "lista-precios": { tipo: "oferta", inventa: "Precios: solo con precios confirmados." },
    "agenda": { tipo: "informacion", inventa: "Agenda: solo con fechas reales." },
    "antes-despues": { tipo: "confianza", inventa: "Antes y después: solo con fotos reales." },
    "linea-tiempo": { tipo: "confianza", inventa: "Historia: solo con fechas reales." }
  };

  /* Objetivos: qué tiene que lograr la landing. Cada uno define el botón principal y el orden de las secciones.
     «oferta» es el lugar de los servicios o productos (se usa el módulo que prefiera el rubro). */
  var OBJETIVOS = {
    reservas: {
      nombre: "Conseguir turnos", accion: "Reservá tu turno", destino: "reserva-turno",
      orden: ["oferta", "quienes-somos", "proceso", "reserva-turno", "preguntas-frecuentes", "donde-nos-encontramos"],
      proceso: ["Elegís el servicio|Contanos qué necesitás y te orientamos.", "Reservás tu turno|Elegí el día y el horario que te queden cómodos.", "Te esperamos|Te confirmamos por WhatsApp antes de la cita."],
      preguntas: ["¿Cómo saco turno?|Desde esta página o escribiéndonos por WhatsApp.", "¿Puedo cambiar el turno?|Sí, avisanos por WhatsApp y lo reprogramamos.", "¿Qué tengo que llevar?|Te lo contamos al confirmar el turno."]
    },
    visitas: {
      nombre: "Que vengan al local", accion: "Cómo llegar", destino: "donde-nos-encontramos",
      orden: ["oferta", "quienes-somos", "galeria-imagenes", "donde-nos-encontramos", "preguntas-frecuentes", "llamado"],
      proceso: ["Mirá la propuesta|Conocé lo que preparamos.", "Consultanos|Escribinos por WhatsApp.", "Vení a visitarnos|Te esperamos en el local."],
      preguntas: ["¿Hace falta reservar?|Escribinos por WhatsApp y te contamos.", "¿Hacen pedidos especiales?|Sí, consultanos con tiempo.", "¿Cómo los contacto?|Por WhatsApp o en el local."]
    },
    consultas: {
      nombre: "Recibir consultas", accion: "Pedí tu presupuesto", destino: "contacto",
      orden: ["oferta", "beneficios", "proceso", "quienes-somos", "preguntas-frecuentes", "contacto"],
      proceso: ["Nos contás qué necesitás|Por WhatsApp o por email.", "Te pasamos una propuesta|Clara y sin compromiso.", "Arrancamos|Te acompañamos en cada paso."],
      preguntas: ["¿Cómo pido un presupuesto?|Escribinos con lo que necesitás y te respondemos.", "¿Trabajan en mi zona?|Contanos dónde estás y lo vemos.", "¿Cómo es el pago?|Te lo detallamos en la propuesta."]
    },
    ventas: {
      nombre: "Vender", accion: "Hacé tu pedido", destino: "contacto",
      orden: ["oferta", "beneficios", "proceso", "preguntas-frecuentes", "donde-nos-encontramos", "contacto"],
      proceso: ["Elegís|Mirá las opciones y consultanos.", "Coordinamos|Te confirmamos disponibilidad y entrega.", "Recibís|Retirás en el local o te lo enviamos."],
      preguntas: ["¿Hacen envíos?|Consultanos por tu zona.", "¿Cómo pago?|Te contamos los medios de pago al confirmar.", "¿Puedo cambiar un producto?|Sí, escribinos y lo resolvemos."]
    }
  };

  var BENEFICIOS = ["Atención personalizada|Te escuchamos y te asesoramos.", "Respuesta rápida|Te contestamos por WhatsApp.", "Cuidado en cada detalle|Trabajamos con dedicación."];

  /* Reglas por rubro (id de las categorías de plantillas.js). */
  var RUBROS = {
    belleza: { objetivo: "reservas", oferta: "servicios-productos", ofertaNombre: "Tratamientos" },
    bienestar: { objetivo: "reservas", oferta: "servicios-productos", ofertaNombre: "Clases", accion: "Reservá tu clase" },
    salud: { objetivo: "reservas", oferta: "servicios-productos", ofertaNombre: "Especialidades", accion: "Pedí tu turno" },
    mascotas: { objetivo: "reservas", oferta: "servicios-productos", ofertaNombre: "Servicios", accion: "Pedí tu turno" },
    automotor: { objetivo: "reservas", oferta: "servicios-productos", ofertaNombre: "Servicios", accion: "Sacá turno en el taller" },
    deportes: { objetivo: "reservas", oferta: "servicios-productos", ofertaNombre: "Actividades", accion: "Reservá tu lugar" },
    gastronomia: { objetivo: "visitas", oferta: "productos", ofertaNombre: "La carta" },
    cultura: { objetivo: "visitas", oferta: "servicios-productos", ofertaNombre: "Propuesta" },
    entretenimiento: { objetivo: "visitas", oferta: "servicios-productos", ofertaNombre: "Propuesta" },
    turismo: { objetivo: "consultas", oferta: "servicios-productos", ofertaNombre: "Destinos", accion: "Armá tu viaje" },
    inmobiliaria: { objetivo: "consultas", oferta: "servicios-productos", ofertaNombre: "Servicios", accion: "Consultá por tu propiedad" },
    educacion: { objetivo: "consultas", oferta: "servicios-productos", ofertaNombre: "Cursos", accion: "Consultá por las clases" },
    servicios: { objetivo: "consultas", oferta: "servicios-productos", ofertaNombre: "Servicios" },
    fotografia: { objetivo: "consultas", oferta: "servicios-productos", ofertaNombre: "Servicios", accion: "Consultá disponibilidad" },
    hogar: { objetivo: "consultas", oferta: "servicios-productos", ofertaNombre: "Servicios" },
    comunidad: { objetivo: "consultas", oferta: "servicios-productos", ofertaNombre: "Qué hacemos", accion: "Sumate" },
    tecnologia: { objetivo: "consultas", oferta: "servicios-productos", ofertaNombre: "Soluciones", accion: "Hablemos" },
    electronica: { objetivo: "ventas", oferta: "productos", ofertaNombre: "Productos" },
    regalos: { objetivo: "ventas", oferta: "productos", ofertaNombre: "Productos", accion: "Encargá el tuyo" }
  };

  var TITULOS = {
    "quienes-somos": "Quiénes somos", "proceso": "Cómo funciona", "reserva-turno": "Reservá tu turno",
    "preguntas-frecuentes": "Preguntas frecuentes", "donde-nos-encontramos": "Dónde estamos", "contacto": "Hablemos",
    "beneficios": "Por qué elegirnos", "galeria-imagenes": "Nuestro espacio", "llamado": ""
  };

  function group(m) { return String(m || "").replace(/-[^-]+$/, ""); }

  function hasData(profile, need) {
    if (need === "direccion") return !!(profile.direccion || "").trim();
    if (need === "contacto") return !!((profile.telefono || "") + (profile.whatsapp || "") + (profile.email || "")).trim();
    return true;
  }

  /* Devuelve el plan de secciones para un rubro: [{grupo, seccion de la plantilla o null, titulo, motivo}] y las omitidas. */
  function plan(categoryId, template, profile) {
    var rule = RUBROS[categoryId] || RUBROS.servicios;
    var goal = OBJETIVOS[rule.objetivo];
    var bySection = {};
    (template.sections || []).forEach(function (section) {
      var g = group(section.m);
      if (!bySection[g]) bySection[g] = section;
    });
    var picked = [];
    var skipped = [];
    var used = {};
    function add(g, motivo, section) {
      if (used[g]) return;
      var meta = MODULOS[g] || {};
      var missing = (meta.necesita || []).filter(function (need) { return !hasData(profile, need); });
      if (meta.inventa) { skipped.push({ grupo: g, motivo: meta.inventa }); return; }
      if (missing.length) {
        skipped.push({ grupo: g, motivo: missing[0] === "direccion" ? "No hay dirección: no se muestra una dirección de ejemplo." : "No hay teléfono ni email." });
        return;
      }
      used[g] = true;
      picked.push({ grupo: g, seccion: section || null, motivo: motivo });
    }
    goal.orden.forEach(function (slot) {
      if (slot === "oferta") {
        var options = [rule.oferta, "servicios-productos", "productos"];
        var g = options.find(function (o) { return bySection[o]; }) || rule.oferta;
        add(g, rule.ofertaNombre + " del comercio", bySection[g]);
        return;
      }
      if (slot === "galeria-imagenes" && !bySection[slot] && !bySection["carrusel-imagenes"]) return;
      if (slot === "galeria-imagenes" && !bySection[slot]) { add("carrusel-imagenes", "Fotos del lugar", bySection["carrusel-imagenes"]); return; }
      add(slot, "Objetivo: " + goal.nombre.toLowerCase(), bySection[slot]);
    });
    // Si falta la sección a la que lleva el botón (por ejemplo, sin dirección), el botón lleva al contacto o a la oferta.
    var destino = rule.destino || goal.destino;
    if (!used[destino]) {
      if (destino !== "contacto" && hasData(profile, "contacto")) add("contacto", "Para que el botón principal tenga a dónde llevar", bySection.contacto);
      destino = used.contacto ? "contacto" : picked[0].grupo;
    }
    (template.sections || []).forEach(function (section) {
      var g = group(section.m);
      if (!used[g] && !skipped.some(function (s) { return s.grupo === g; }) && MODULOS[g] && MODULOS[g].inventa) skipped.push({ grupo: g, motivo: MODULOS[g].inventa });
    });
    return {
      objetivo: rule.objetivo, objetivoNombre: goal.nombre,
      accion: destino === (rule.destino || goal.destino) ? (rule.accion || goal.accion) : "Consultanos",
      destino: destino, ofertaNombre: rule.ofertaNombre, secciones: picked, omitidas: skipped,
      proceso: goal.proceso, preguntas: goal.preguntas, beneficios: BENEFICIOS
    };
  }

  var api = { MODULOS: MODULOS, OBJETIVOS: OBJETIVOS, RUBROS: RUBROS, TITULOS: TITULOS, plan: plan, group: group };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.LanzateRubros = api;
})(typeof window !== "undefined" ? window : this);
