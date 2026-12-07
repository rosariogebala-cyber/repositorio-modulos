# Entorno de prueba (staging)

Producción y la vista previa de Vercel (Preview) comparten el mismo token de GitHub. Por eso, mientras no
haya repos de prueba, **Preview es de solo lectura**: se puede mirar todo, pero no guardar.

Para tener un entorno de prueba donde sí se pueda guardar sin tocar los datos reales:

1. En GitHub, crear dos repos privados de prueba, por ejemplo `lanzate-datos-prueba` y
   `repositorio-modulos-prueba`. En el de datos, copiar la carpeta de un cliente de ejemplo.
2. Crear un token fine-grained que **solo** tenga acceso a esos dos repos (Contents: lectura y escritura).
3. En Vercel → Settings → Environment Variables, cargar estas variables **solo para Preview**:
   - `GITHUB_TOKEN`: el token del paso 2.
   - `LANZATE_DATOS_REPO`: `rosariogebala-cyber/lanzate-datos-prueba`
   - `LANZATE_REPO`: `rosariogebala-cyber/repositorio-modulos-prueba`
   - `LANZATE_PREVIEW_SANDBOX`: `1`
4. Volver a desplegar cualquier rama: su link de Preview ya guarda en los repos de prueba.

El servidor solo habilita el guardado en Preview si los dos repos son distintos de los de producción. Si se
carga `LANZATE_PREVIEW_SANDBOX=1` por error sin cambiar los repos, Preview sigue en solo lectura.

## Variables nuevas de diciembre de 2026

| Variable | Para qué | Dónde |
|---|---|---|
| `RESEND_API_KEY` | Aviso por email de cada consulta nueva | Production |
| `LANZATE_AVISOS_DESDE` | Remitente verificado en Resend, ej. `Lanzate <avisos@lanzate.com.ar>` | Production |
| `LANZATE_AVISOS_COPIA` | Email que recibe copia de todas las consultas (opcional) | Production |

El tope mensual de IA se cambia con `iaLimiteMensual` en `data/config` (por defecto, 300 pedidos por mes).
