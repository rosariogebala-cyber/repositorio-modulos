import { readFileSync, writeFileSync } from 'node:fs';

const file = process.argv[2];
if (!file) throw new Error('Falta el HTML de Studio.');
let html = readFileSync(file, 'utf8');
function replaceOnce(before, after) {
  if (html.split(before).length !== 2) throw new Error('No se encontró un anclaje único: ' + before.slice(0, 100));
  html = html.replace(before, after);
}
replaceOnce('<title>Email marketing, maquetado web y ads para agencias | Lanzate Studio</title>', '<title>Email marketing, diseño y desarrollo web y ads | Lanzate Studio</title>');
replaceOnce('Tu equipo de producción digital: templates de email responsive, landings maquetadas desde Figma y playable ads en HTML, CSS y JavaScript. Para agencias y equipos de marketing.', 'Email marketing, diseño y desarrollo web a medida y playable ads. Soluciones digitales originales para marcas, agencias y negocios.');
replaceOnce('"description": "Email marketing, maquetado web y ads para agencias y equipos de marketing."', '"description": "Email marketing, diseño y desarrollo web y publicidad interactiva para marcas, agencias y negocios."');
replaceOnce('<a href="#maquetado">Maquetado</a>', '<a href="#maquetado">Web</a>');
replaceOnce('<a href="https://www.lanzate.com.ar/negocios/">Negocios</a>', '<a href="https://www.lanzate.com.ar/negocios/">Creá tu web</a>');
replaceOnce('Email marketing · Maquetado web · Ads', 'Email marketing · Diseño web · Ads');
replaceOnce('aria-label="Ver maquetado"', 'aria-label="Ver diseño y desarrollo web"');
html=html.replaceAll('> Maquetado web</span>', '> Diseño web</span>');
replaceOnce('<h3>Maquetado web</h3>', '<h3>Diseño y desarrollo web</h3>');
replaceOnce('Landings y sitios pasados de Figma a HTML, CSS y JavaScript, fieles al diseño y listos para cualquier pantalla.', 'Diseñamos y desarrollamos landings y sitios originales, desde cero o a partir de tu diseño en Figma. Listos para cualquier pantalla.');
replaceOnce('Ver el comparador <i class="bi bi-arrow-right"></i>', 'Explorar soluciones web <i class="bi bi-arrow-right"></i>');
replaceOnce('<p class="kicker">Maquetado web</p>', '<p class="kicker">Diseño y desarrollo web</p>');
replaceOnce('<a href="#maquetado">Maquetado web</a>', '<a href="#maquetado">Diseño y desarrollo web</a>');
replaceOnce('<a href="https://www.lanzate.com.ar/negocios/">Lanzate Negocios</a>', '<a href="https://www.lanzate.com.ar/negocios/">Creá tu web</a>');
replaceOnce('Email marketing, maquetado web y ads para agencias y equipos de marketing. Hecho en Argentina.', 'Email marketing, diseño y desarrollo web y publicidad interactiva. Hecho en Argentina.');
replaceOnce('<link rel="stylesheet" href="css/studio.css">', '<link rel="stylesheet" href="css/studio.css">\n  <link rel="stylesheet" href="css/web-cta.css">');
const anchor = '        </div>\n      </div>\n    </section>\n\n    <!-- ADS -->';
replaceOnce(anchor, `        </div>

        <section class="boceto-box web-cta" aria-labelledby="web-cta-title">
          <div class="boceto-copy">
            <h3 id="web-cta-title" class="lz-manifesto"><span class="lz-manifesto-lead">No vendemos páginas web.</span> <span class="lz-manifesto-main">Diseñamos <em>experiencias digitales</em> que hacen que tu marca se destaque.</span></h3>
            <p>Tu identidad, tu historia y tus objetivos. Desde la primera idea hasta la publicación.</p>
          </div>
          <div class="boceto-actions">
            <a class="btn btn-lime btn-lg" href="https://www.lanzate.com.ar/negocios/">Descubrí lo que podemos crear <i class="bi bi-arrow-right" aria-hidden="true"></i></a>
            <p>Solicitá tu demo gratuita.</p>
          </div>
        </section>
      </div>
    </section>

    <!-- ADS -->`);
writeFileSync(file, html);
