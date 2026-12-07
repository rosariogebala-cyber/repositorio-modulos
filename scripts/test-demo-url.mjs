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
      const { choice, revisar } = demo.demoChoice(template, profile);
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
  const { choice } = demo.demoChoice(category.templates[demo.pickTemplate(category, profile)], profile);
  const section = choice.sections.find((s) => /^(servicios-productos|productos|beneficios)-/.test(s.m));
  assert.deepEqual(section.items.map((i) => i.split("|")[0]), ["Limpieza facial", "Depilación"]);
});

test("si se quita la sección del botón principal, el botón pasa a uno genérico", () => {
  const category = categories.find((c) => c.id === "gastronomia");
  category.templates.forEach((template) => {
    const { choice } = demo.demoChoice(template, { nombre: "X" });
    if (template.target && !choice.target) assert.equal(choice.action, "Consultanos");
  });
});
