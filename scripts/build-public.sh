#!/bin/sh
# Vercel: copia a public/ lo que se sirve tal cual. Las páginas del panel, las landings (l/) y los datos
# (data/*.js) quedan afuera: los sirve el servidor, que pide la clave y los lee frescos de GitHub.
set -e
rm -rf public
mkdir public
cp -R 404.html css js assets maquetas portal Proyectos public/
cp index.html public/biblioteca.html
mkdir -p public/data
cp data/modules.js data/modules.json public/data/
for page in inicio briefs estadisticas configuracion gestion-clientes constructor landings clientes cliente reglas; do
  rm -f "public/maquetas/$page.html"
done

# Publish pinned commercial site locally.
commercial_tmp="$(mktemp -d)"
trap 'rm -rf "$commercial_tmp"' EXIT HUP INT TERM
curl -fsSL --retry 3 -o "$commercial_tmp/site.tar.gz" https://codeload.github.com/rosariogebala-cyber/lanzate/tar.gz/fb81504c60ceba4b19ea922c6f89c7573f4e8c8f
tar -xzf "$commercial_tmp/site.tar.gz" -C "$commercial_tmp" --strip-components=1
mkdir -p public/site_demo
for file in "$commercial_tmp"/*.html; do cp "$file" public/site_demo/; done
for dir in css js img assets fonts vendor; do
  if [ -d "$commercial_tmp/$dir" ]; then cp -R "$commercial_tmp/$dir" public/site_demo/; fi
done
test -s public/site_demo/index.html
test -s public/site_demo/js/main.js
test -s public/site_demo/css/main.css

# Publicar Lanzate Negocios desde su repositorio comercial (versión auditada).
# Se mantiene /site_demo/ intacto; el sitio comercial no requiere llamadas
# al repositorio durante las visitas y no altera el panel ni sus datos.
negocios_tmp="$commercial_tmp/negocios"
mkdir -p "$negocios_tmp"
curl -fsSL --retry 3 -o "$negocios_tmp/site.tar.gz" https://codeload.github.com/rosariogebala-cyber/lanzate/tar.gz/a2a7d06041c8c94b40166df2a967518b90cd9732
tar -xzf "$negocios_tmp/site.tar.gz" -C "$negocios_tmp" --strip-components=1
mkdir -p public/negocios
for file in "$negocios_tmp"/*.html "$negocios_tmp"/sitemap.xml; do
  cp "$file" public/negocios/
done
for dir in css js img assets fonts vendor rubros proyectos; do
  if [ -d "$negocios_tmp/$dir" ]; then cp -R "$negocios_tmp/$dir" public/negocios/; fi
done
# La oferta comercial nueva reemplaza los textos antiguos, sin tocar las demos ni los términos históricos.
cp -R negocios-oferta/. public/negocios/
# Adaptar URLs canónicas, redes sociales y sitemap al nuevo dominio.
find public/negocios -type f \( -name '*.html' -o -name '*.xml' \) -exec sed -i 's|https://rosariogebala-cyber.github.io/lanzate/|https://www.lanzate.com.ar/negocios/|g;s|<base href="/lanzate/">|<base href="/negocios/">|g' {} +
test -s public/negocios/index.html
test -s public/negocios/planes.html
test -s public/negocios/js/main.js
test -s public/negocios/css/main.css
test -s public/negocios/rubros/barberias/index.html
test -s public/negocios/proyectos/portal-pilates/index.html
for demo in barberia-la-esquilada ferreteria-bulon yoga-marea; do test -s "public/negocios/proyectos/$demo/index.html"; done
test -s public/negocios/proyectos/compartido/demo.js
grep -q 'www.lanzate.com.ar/negocios/' public/negocios/index.html

# Invalidar caché de los scripts de medición al cambiar su versión.
find public/negocios -type f -name '*.html' -exec sed -Ei 's#(js/(config|medicion)\.js)(\?v=[^"]*)?"#\1?v=conversion-20270101"#g' {} +


# Studio is the public homepage. Keep its CSS/JS isolated from the platform.
studio_tmp="$commercial_tmp/studio"
mkdir -p "$studio_tmp"
curl -fsSL --retry 3 -o "$studio_tmp/studio.tar.gz" https://codeload.github.com/rosariogebala-cyber/lanzate-studio/tar.gz/0a73da1c4b6f5435e063a116c8df841c338445ea
tar -xzf "$studio_tmp/studio.tar.gz" -C "$studio_tmp" --strip-components=1
cp "$studio_tmp/index.html" public/index.html
node scripts/studio-web-cta.mjs public/index.html
mkdir -p public/studio-assets public/ads
cp -R "$studio_tmp/css" "$studio_tmp/js" "$studio_tmp/fonts" public/studio-assets/
cp studio-oferta/web-cta.css public/studio-assets/css/web-cta.css
# Conservar el contraste del hero de Studio que ya está publicado.
sed -i 's|^\.hero-sub { max-width: 520px; color: rgba(255, 255, 255, .86); font-size: 17.5px; line-height: 1.55; }$|.hero-sub { max-width: 520px; color: #fff; font-size: 17.5px; line-height: 1.55; text-shadow: 0 1px 14px rgba(16, 8, 48, .7); }|' public/studio-assets/css/styles.css
for dir in img emails maquetado instagram playable-ads; do
  test ! -e "public/$dir"
  cp -R "$studio_tmp/$dir" public/
done
cp -R "$studio_tmp/ads/demos" public/ads/
# Only rewrite the homepage's stylesheet and script URLs. Anchor navigation,
# demo iframes and linked images keep their original root-relative behavior.
sed -i 's|href="css/|href="studio-assets/css/|g;s|src="js/|src="studio-assets/js/|g' public/index.html public/playable-ads/index.html
find public/index.html public/playable-ads/index.html -type f -exec sed -Ei 's#(studio-assets/(css|js)/[^"?]+)(\?v=[^"]*)?"#\1?v=20261228hero"#g' {} +
sed -i 's|studio-assets/css/web-cta.css?v=20261228hero|studio-assets/css/web-cta.css?v=manifiesto-20270101|g' public/index.html
for file in studio-assets/css/styles.css studio-assets/css/icons.css studio-assets/fonts/icons.woff2 studio-assets/css/studio.css studio-assets/js/config.js studio-assets/js/main.js studio-assets/js/studio.js studio-assets/js/stats.js img/hero-email.webp img/hero-ad.webp img/hero-landing.webp img/share.jpg emails/zumbo-newsletter.html emails/volcan-promo.html emails/cometa-bienvenida.html maquetado/zumbo/index.html maquetado/zumbo/diseno.jpg ads/demos/volcan-plataformas/index.html ads/demos/rayo-penales/index.html ads/demos/cometa-runner/index.html ads/demos/pingui-ruleta/index.html ads/demos/tranvia-raspadita/index.html ads/demos/fruti-memory/index.html ads/demos/zumbo-banners/index.html ads/demos/tranvia-banners/index.html ads/demos/pingui-banners/index.html; do
  test -s "public/$file"
done
grep -q 'Lanzate Studio' public/index.html
grep -q 'share.jpg' public/index.html
grep -q 'instagram.com/lanzateok/' public/studio-assets/js/config.js
test -s public/instagram/index.html
test -s public/playable-ads/index.html
test -s public/studio-assets/css/playables.css
grep -q 'www.lanzate.com.ar/negocios/' public/index.html
grep -q 'id="web-cta-title"' public/index.html
test -s public/studio-assets/css/web-cta.css
cat > public/sitemap.xml <<'STUDIO_SITEMAP'
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://www.lanzate.com.ar/</loc></url>
  <url><loc>https://www.lanzate.com.ar/playable-ads/</loc></url>
  <url><loc>https://www.lanzate.com.ar/negocios/</loc><lastmod>2027-01-01</lastmod></url>
</urlset>
STUDIO_SITEMAP

# Formulario público recuperado de producción. Su base apunta al backend de Studio;
# no se copian credenciales ni se redirige la API privada de briefs.
mkdir -p public/funnel
cp funnel/index.html public/funnel/index.html
cp funnel/funnel.js public/funnel/funnel.js
node --check public/funnel/funnel.js
test -s public/funnel/index.html
grep -Fq 'https://lanzate-studio-panel.vercel.app/crea-tu-web/' public/funnel/index.html
grep -Fq 'https://www.lanzate.com.ar/funnel' public/funnel/index.html

# Robots del dominio: no sustituye la autenticación de zonas privadas.
cat > public/robots.txt <<'ROBOTS'
User-agent: *
Disallow: /portal/
Disallow: /maquetas/
Disallow: /api/
Disallow: /data/
Disallow: /pedidos/
Disallow: /site_demo/
Sitemap: https://www.lanzate.com.ar/sitemap.xml
Sitemap: https://www.lanzate.com.ar/negocios/sitemap.xml
ROBOTS

# Propuestas para prospectos: solo por link directo, sin menú ni sitemap y con noindex.
test ! -e public/propuestas
cp -R propuestas public/propuestas
for file in public/propuestas/*.html; do grep -q 'name="robots" content="noindex' "$file"; done

# Renovar también CSS y JS de la interfaz tras las correcciones.
find public/negocios -type f -name '*.html' -exec sed -Ei 's#((css/main\.css|js/main\.js))(\?v=[^"]*)?"#\1?v=20261216landing"#g' {} +

# Unificar la presentación profesional en todos los sitios comerciales publicados.
node scripts/normalize-professional-bio.mjs public

# Recursos comerciales compartidos y recorrido de campaña.
cp studio-oferta/growth.css public/studio-assets/css/growth.css
cp studio-oferta/growth.js public/studio-assets/js/growth.js
cp studio-oferta/pingui-email.html public/emails/pingui-campana.html
node --check public/studio-assets/js/growth.js
node scripts/growth-commercial.mjs public
grep -q 'id="campana-integral"' public/index.html
grep -q 'id="campana-integral"' public/negocios/index.html
grep -q 'id="lz-advisor-title"' public/negocios/index.html
test -s public/negocios/proyectos/pingui-tienda/index.html
