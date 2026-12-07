#!/bin/sh
# Vercel: copia a public/ lo que se sirve tal cual. Las páginas del panel, las landings (l/) y los datos
# (data/*.js) quedan afuera: los sirve el servidor, que pide la clave y los lee frescos de GitHub.
set -e
rm -rf public
mkdir public
cp -R 404.html css js assets maquetas portal Proyectos public/
cp index.html public/biblioteca.html
cp prelanzamiento/index.html public/index.html
mkdir -p public/data
cp data/modules.js data/modules.json public/data/
for page in constructor landings clientes cliente reglas; do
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
curl -fsSL --retry 3 -o "$negocios_tmp/site.tar.gz" https://codeload.github.com/rosariogebala-cyber/lanzate/tar.gz/6a458b02ae37a0e6e82e3d2223c46a4e667f9f48
tar -xzf "$negocios_tmp/site.tar.gz" -C "$negocios_tmp" --strip-components=1
mkdir -p public/negocios
for file in "$negocios_tmp"/*.html "$negocios_tmp"/sitemap.xml; do
  cp "$file" public/negocios/
done
for dir in css js img assets fonts vendor rubros proyectos; do
  if [ -d "$negocios_tmp/$dir" ]; then cp -R "$negocios_tmp/$dir" public/negocios/; fi
done
# Adaptar URLs canónicas, redes sociales y sitemap al nuevo dominio.
find public/negocios -type f \( -name '*.html' -o -name '*.xml' \) -exec sed -i 's|https://rosariogebala-cyber.github.io/lanzate/|https://www.lanzate.com.ar/negocios/|g;s|<base href="/lanzate/">|<base href="/negocios/">|g' {} +
test -s public/negocios/index.html
test -s public/negocios/js/main.js
test -s public/negocios/css/main.css
test -s public/negocios/rubros/barberias/index.html
test -s public/negocios/proyectos/portal-pilates/index.html
grep -q 'www.lanzate.com.ar/negocios/' public/negocios/index.html

# Invalidar caché de los scripts de medición al cambiar su versión.
find public/negocios -type f -name '*.html' -exec sed -Ei 's#(js/(config|medicion)\.js)(\?v=[^"]*)?"#\1?v=20261207sprint"#g' {} +

# Robots del dominio: no sustituye la autenticación de zonas privadas.
cat > public/robots.txt <<'ROBOTS'
User-agent: *
Disallow: /portal/
Disallow: /maquetas/
Disallow: /api/
Disallow: /data/
Disallow: /pedidos/
Disallow: /site_demo/
Sitemap: https://www.lanzate.com.ar/negocios/sitemap.xml
ROBOTS

# Renovar también CSS y JS de la interfaz tras las correcciones.
find public/negocios -type f -name '*.html' -exec sed -Ei 's#((css/main\\.css|js/main\\.js))(\\?v=[^"]*)?"#\\1?v=20261207sprint"#g' {} +
