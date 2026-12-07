// Demo desde una URL: rubro por palabras clave y limpieza de lo inventado por la plantilla.
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const require = createRequire(import.meta.url);
const demo = require("../maquetas/js/demo-url.js");
const sandbox = { window: {} };
vm.runInNewContext(readFileSync(new URL("../maquetas/js/plantillas.js", import.meta.url), "utf8"), sandbox);
const categories = sandbox.window.LanzatePlantillas;

test("detecta el rubro con claridad", () => {
  const r = demo.detectRubro({ nombre: "Panadería Lola", texto_rubro: "panadería artesanal, pastelería y café de especialidad" }, categories);
  assert.equal(r.categoria, "gastronomia");
  assert.equal(r.seguro, true);
});

test("pide elegir cuando no hay palabras del rubro", () => {
  const r = demo.detectRubro({ nombre: "Lola", texto_rubro: "bienvenidos a nuestra página" }, categories);
  assert.equal(r.seguro, false);
});

test("pide elegir cuando dos rubros empatan", () => {
  const r = demo.detectRubro({ nombre: "Centro Norte", texto_rubro: "yoga, pilates, consultorio de nutrición y psicología" }, categories);
  assert.equal(r.seguro, false);
  assert.ok(r.candidatos.length >= 2);
});

test("ninguna plantilla deja reseñas, cifras, precios ni equipo inventados", () => {
  const profile = { nombre: "Comercio Real", descripcion: "Atendemos en el barrio desde hace años.", servicios: ["Servicio uno", "Servicio dos", "Servicio tres"] };
  for (const category of categories) {
    category.templates.forEach((template) => {
      const { choice, revisar } = demo.demoChoice(template, profile, category.id);
      const label = category.id + " / " + template.name;
      assert.equal(choice.name, "Comercio Real", label);
      assert.ok(!choice.sections.some((s) => demo.FAKE_SECTIONS.test(s.m)), label + ": quedó una sección inventada");
      assert.ok(!choice.quotes && !choice.people, label + ": quedaron testimonios");
      assert.notEqual(choice.hero, "datos", label + ": portada con cifras");
      const texts = [choice.title, choice.lead, choice.action, choice.closing].concat(choice.highlights || []);
      choice.sections.forEach((s) => {
        texts.push(s.title || "", s.lead || "");
        (s.items || []).forEach((item) => { const parts = item.split("|"); assert.ok(parts.length <= 3, label + ": quedó un precio"); texts.push(...parts); });
        texts.push(...(s.body || []), ...(s.bullets || []), ...(s.services || []));
      });
      texts.forEach((t) => assert.doesNotMatch(String(t), /\d|\$|USD|★/, label + ": «" + t + "»"));
      assert.ok(revisar.some((r) => /Fotos/.test(r)), label);
      assert.notEqual(template.name, "Comercio Real", "no modifica la plantilla original");
    });
  }
});

test("usa los servicios reales en la sección de servicios", () => {
  const category = categories.find((c) => c.id === "belleza");
  const profile = { nombre: "Estética Sol", servicios: ["Limpieza facial", "Depilación"] };
  const { choice } = demo.demoChoice(category.templates[demo.pickTemplate(category, profile)], profile, "belleza");
  const section = choice.sections.find((s) => /^(servicios-productos|productos)-/.test(s.m));
  assert.deepEqual(section.items.map((i) => i.split("|")[0]), ["Limpieza facial", "Depilación"]);
});

test("si se quita la sección del botón principal, el botón pasa a uno genérico", () => {
  const category = categories.find((c) => c.id === "gastronomia");
  category.templates.forEach((template) => {
    const { choice } = demo.demoChoice(template, { nombre: "X" }, "gastronomia");
    assert.ok(choice.sections.some((s) => s.m.indexOf(choice.target) === 0), template.name + ": el botón lleva a una sección que no está");
  });
});

const rubros = require("../maquetas/js/rubros.js");

test("cada rubro tiene reglas y cada objetivo arma una estructura distinta", () => {
  for (const category of categories) assert.ok(rubros.RUBROS[category.id], "falta la regla de " + category.id);
  const firma = (id) => {
    const category = categories.find((c) => c.id === id);
    const profile = { nombre: "X", direccion: "Av. Siempre Viva 742", telefono: "+54 11 4555-1234", servicios: ["Uno", "Dos"] };
    return demo.demoChoice(category.templates[0], profile, id).choice.sections.map((s) => rubros.group(s.m)).join(",");
  };
  const porObjetivo = {};
  for (const [id, regla] of Object.entries(rubros.RUBROS)) (porObjetivo[regla.objetivo] ||= new Set()).add(firma(id));
  const objetivos = Object.keys(porObjetivo).map((o) => [...porObjetivo[o]][0]);
  assert.equal(new Set(objetivos).size, objetivos.length, "dos objetivos con la misma estructura");
  assert.match(firma("belleza"), /reserva-turno/);
  assert.match(firma("inmobiliaria"), /contacto/);
  assert.doesNotMatch(firma("inmobiliaria"), /reserva-turno/);
});

test("sin dirección no hay sección de ubicación y el botón no queda colgado", () => {
  for (const category of categories) category.templates.forEach((template) => {
    const { choice } = demo.demoChoice(template, { nombre: "X", telefono: "+54 11 4555-1234" }, category.id);
    assert.ok(!choice.sections.some((s) => /^donde-nos-encontramos-/.test(s.m)), category.id + ": ubicación sin dirección");
    assert.ok(choice.sections.some((s) => s.m.indexOf(choice.target) === 0), category.id + " / " + template.name + ": botón sin destino");
  });
  const { choice } = demo.demoChoice(categories.find((c) => c.id === "gastronomia").templates[0], { nombre: "X" }, "gastronomia");
  assert.ok(!choice.sections.some((s) => /^contacto-/.test(s.m)), "contacto sin datos de contacto");
});

test("las secciones nuevas usan variantes que existen", () => {
  const html = readFileSync(new URL("../maquetas/index.html", import.meta.url), "utf8");
  for (const category of categories) category.templates.forEach((template) => {
    const { choice } = demo.demoChoice(template, { nombre: "X", direccion: "Calle 1 100", telefono: "+54 11 4555-1234" }, category.id);
    choice.sections.forEach((s) => assert.ok(html.includes('id="' + s.m + '"'), category.id + ": no existe " + s.m));
  });
});
