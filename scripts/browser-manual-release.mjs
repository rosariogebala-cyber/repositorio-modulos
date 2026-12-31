import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';

const base = new URL(process.env.QA_BASE);
assert.equal(base.hostname, '127.0.0.1');
assert.equal(base.protocol, 'https:');
const source = '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>QA manual</title><meta name="description" content="Web ficticia QA"><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main><h1>Web ficticia QA</h1><p>Versión estática de prueba.</p></main></body></html>';
const allowedStatic = new Set(['fonts.googleapis.com', 'fonts.gstatic.com', 'cdn.jsdelivr.net']);
// Solo el servidor de QA en loopback utiliza un certificado autofirmado.
// Chromium no aplica ignoreHTTPSErrors del contexto al gestor de descargas.
const browser = await chromium.launch({args:['--ignore-certificate-errors']});
const report = [];
try {
  for (const width of [1440, 375]) {
    const context = await browser.newContext({ viewport: { width, height: 900 }, ignoreHTTPSErrors: true, acceptDownloads: true });
    try {
      await context.route('**/*', route => {
        const u = new URL(route.request().url());
        if (u.origin === base.origin || (u.protocol === 'https:' && allowedStatic.has(u.hostname) && route.request().method() === 'GET' && ['stylesheet','font'].includes(route.request().resourceType()))) return route.continue();
        return route.abort();
      });
      await context.addCookies(Object.entries(JSON.parse(process.env.QA_COOKIES)).map(([name,value])=>({name,value,url:base.origin,httpOnly:true,secure:true})));
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', e => errors.push(String(e)));
      page.on('dialog', d => d.accept());
      const response = await page.goto(base.origin + '/maquetas/landings.html', {waitUntil:'domcontentloaded'});
      assert.equal(response.status(), 200);
      await page.getByRole('button', {name:'Web a medida',exact:true}).click();
      const create = page.getByRole('dialog', {name:'Nueva web a medida'});
      await create.locator('select[name=cliente]').selectOption(process.env.QA_CLIENT_ID);
      await create.locator('input[name=nombre]').fill('Web ficticia QA ' + width);
      await create.locator('input[type=file]').setInputFiles({name:'qa.html',mimeType:'text/html',buffer:Buffer.from(source)});
      await create.getByRole('button', {name:'Crear borrador HTML'}).click();
      const editor = page.getByRole('dialog', {name:'Web ficticia QA ' + width});
      await editor.getByText('Aprobá la revisión para habilitar la descarga.',{exact:true}).waitFor();
      assert.equal(await editor.locator('[data-manual-package]').isVisible(),false);
      await editor.getByRole('button',{name:'Ver vista previa aislada'}).click();
      await editor.frameLocator('iframe').getByRole('heading',{name:'Web ficticia QA'}).waitFor();
      await editor.getByRole('button',{name:'Ocultar vista previa'}).click();
      await editor.getByRole('button',{name:'Enviar a revisión'}).click();
      const creativeChecks = editor.locator('[data-manual-creative-list] input[type=checkbox]');
      await creativeChecks.first().waitFor({state:'attached'});
      assert.equal(await creativeChecks.count(),7);
      for (const check of await creativeChecks.all()) await check.check();
      await editor.getByRole('button',{name:'Aprobar para exportación'}).click();
      await editor.getByText('Paquete listo para descargar.',{exact:true}).waitFor();
      const el = editor.locator('[data-manual-package]');
      await el.scrollIntoViewIfNeeded();
      assert.ok(await el.isVisible());
      assert.ok(await editor.evaluate(e=>e.scrollWidth<=e.clientWidth+1),'Desborde horizontal del diálogo');
      const box = await editor.boundingBox();
      assert.ok(box.x>=0 && box.x+box.width<=width+1,'Diálogo fuera de pantalla');
      await page.screenshot({path:'manual-release-'+width+'.png'});
      const target = new URL(await el.getAttribute('href'),base.origin);
      const packageResponse = await context.request.get(target.href);
      assert.equal(packageResponse.status(),200);
      assert.match(packageResponse.headers()['content-disposition'],/-publicacion\.zip"/);
      const [download] = await Promise.all([page.waitForEvent('download'),el.click()]);
      assert.equal(await download.failure(), null);
      assert.match(download.suggestedFilename(),/-publicacion\.zip$/);
      const zip = await fs.readFile(await download.path());
      assert.equal(zip.subarray(0,4).toString('hex'),'504b0304');
      assert.deepEqual(errors,[]);
      // Registrar el alojamiento en la ficha real de QA, sin acceder a dominios externos.
      const hostingPage = await context.newPage();
      hostingPage.on('pageerror', e => errors.push(String(e)));
      hostingPage.on('dialog', d => d.type() === 'confirm' ? d.accept() : d.dismiss());
      const profile = await hostingPage.goto(base.origin + '/maquetas/cliente.html?id=' + process.env.QA_CLIENT_ID);
      assert.equal(profile.status(),200);
      const hosting = hostingPage.locator('[data-hosting]');
      const web = hosting.locator('[data-hosting-web]');
      await web.locator('option').filter({hasText:'Web ficticia QA ' + width}).waitFor({state:'attached'});
      await web.selectOption({label:'Web ficticia QA ' + width});
      const hostForm = hosting.locator('[data-hosting-form]');
      await hostForm.locator('[name=estado]').selectOption('publicada_externa');
      await hostForm.locator('[name=proveedor]').selectOption('hostinger');
      await hostForm.locator('[name=titular]').selectOption('cliente');
      await hostForm.locator('[name=dominio]').fill('qa-negocio.com.ar');
      await hostForm.locator('[name=url_publica]').fill('https://qa-negocio.com.ar/');
      await hostForm.locator('[name=renovacion_dominio]').fill('2000-01-01');
      await hostForm.locator('[name=fecha_publicacion]').fill('2000-01-01');
      await hostForm.locator('[name=confirmado]').check();
      await hostForm.getByRole('button',{name:'Guardar alojamiento'}).click();
      await hosting.getByText('Registro guardado. No se modificó el alojamiento real.',{exact:true}).waitFor();
      assert.equal(await hosting.locator('[data-hosting-link]').getAttribute('href'),'https://qa-negocio.com.ar/');
      await hosting.locator('[data-hosting-summary]').scrollIntoViewIfNeeded();
      assert.ok(await hosting.evaluate(e=>e.scrollWidth<=e.clientWidth+1),'Desborde horizontal de alojamiento');
      await hostingPage.screenshot({path:'manual-release-hosting-'+width+'.png'});
      // Una propuesta comercial sin planes ni cobros automáticos.
      const quoteClientResponse = await context.request.post(base.origin + '/api/clientes',{data:{nombre:'Presupuesto QA '+width,tipo_cliente:'real'}});
      assert.equal(quoteClientResponse.status(),200);
      const quoteClient = await quoteClientResponse.json();
      const quotePage = await context.newPage();
      quotePage.on('pageerror', e => errors.push(String(e)));
      quotePage.on('dialog', d => d.type() === 'confirm' ? d.accept() : d.dismiss());
      await quotePage.goto(base.origin+'/maquetas/cliente.html?id='+quoteClient.id);
      const proposal = quotePage.locator('[data-commercial-proposal]');
      await proposal.getByText('Propuestas actualizadas.',{exact:true}).waitFor();
      await proposal.locator('[data-proposal-select]').selectOption('');
      const quote = proposal.locator('[data-proposal-form]');
      await quote.locator('[name=titulo]').fill('Propuesta QA ' + width);
      await quote.locator('[name=alcance]').fill('Header y hero originales, implementación y publicación.');
      await quote.locator('[name=mantenimiento]').fill('Alojamiento y soporte acordados.');
      await quote.locator('[name=condiciones]').fill('50% al empezar, 50% antes de publicar.');
      await quote.locator('[name=inicial_centavos]').fill('12345');
      await quote.locator('[name=mensual_centavos]').fill('1234.50');
      await quote.getByRole('button',{name:'Guardar borrador',exact:true}).click();
      await proposal.getByText('Borrador guardado.',{exact:true}).waitFor();
      await quote.getByRole('button',{name:'Registrar envío',exact:true}).click();
      await proposal.getByText(/Envío registrado ·/).waitFor();
      await quote.getByRole('button',{name:'Registrar aceptación',exact:true}).click();
      await proposal.getByText(/Aceptación registrada ·/).waitFor();
      assert.ok(await quote.locator('[name=inicial_centavos]').isDisabled());
      assert.ok(await proposal.evaluate(e=>e.scrollWidth<=e.clientWidth+1),'Desborde horizontal del presupuesto');
      await quotePage.screenshot({path:'manual-release-proposal-'+width+'.png'});
      await quotePage.close();
      // Probar una edición real en el panel y verificar que no se pueda descargar el ZIP anterior.
      await editor.locator('input[type=file]').setInputFiles({name:'corregir.html',mimeType:'text/html',buffer:Buffer.from(source.replace('Versión estática de prueba.','Nueva versión.'))});
      await editor.getByRole('button',{name:'Guardar HTML privado'}).click();
      await editor.getByText('Aprobá la revisión para habilitar la descarga.',{exact:true}).waitFor();
      assert.equal(await el.isVisible(),false);
      await hosting.getByRole('button',{name:'Actualizar',exact:true}).click();
      await hosting.getByText(/Hay cambios posteriores a la versión externa registrada/).waitFor();
      assert.deepEqual(errors,[]);
      await hostingPage.goto(base.origin + "/maquetas/reglas.html#creatividad");
      await hostingPage.getByRole("heading",{name:"Una web con identidad propia"}).waitFor();
      await hostingPage.getByText("Hero diseñado desde cero",{exact:true}).waitFor();
      assert.equal(await hostingPage.locator("[data-rg-creative] li").count(),7);
      await hostingPage.getByRole("tab",{name:"Resumen"}).click();
      assert.ok((await hostingPage.locator("[data-rg-summary]").innerText()).includes("Hero diseñado desde cero"));
      await hostingPage.close();
      report.push({width, create:true, preview:true, approval:true, zip:true, hosting:true, proposal:true, approvalReset:true, horizontalOverflow:false});
      console.log(width+'px: carga, preview, revisión, ZIP, alojamiento y edición verificados');
    } finally { await context.close(); }
  }
} finally {
  await browser.close();
  await fs.writeFile('manual-release-report.json',JSON.stringify(report,null,2));
}
