# La Pillé · web

Sitio estático. Las ofertas salen de `ofertas.json`; los links de Telegram y del formulario, de `config.js`.

## Una oferta en `ofertas.json`

```json
{
  "id": "freidora-5l",
  "nombre": "Freidora de aire 5 litros",
  "categoria": "Hogar y cocina",
  "precio": 49990,
  "minimo": 52990,
  "habitual": 69990,
  "fechaMinimo": "2026-10-14",
  "veredicto": "compra",
  "porque": "El precio más bajo que hemos visto en 90 días.",
  "link": "https://… (link de afiliado)",
  "foto": "https://… (foto de la publicación)",
  "verificado": "2026-11-29T20:00:00Z",
  "vence": "2026-12-01T03:00:00Z",
  "pedidos": 0,
  "colecciones": ["Black Friday verificado"]
}
```

- `categoria`: Moda y accesorios, Zapatillas y deporte, Belleza, Juguetes y niños, Hogar y cocina, Electrohogar, Tecnología o Gamer.
- `veredicto`:
  - `compra` = **Pillé**: va a Ofertas de hoy y al canal de Telegram.
  - `buen-precio` = **Buen precio**: va a Ofertas de hoy (después de las Pillé). No va al canal.
  - `espera` = **Espérate**: va a No caigas (acepta `tiendaDice`, por ejemplo "−59%"). No va al canal. Solo Mercado Libre (Creators F prohíbe comentarios negativos).
- `tiendaUrl`: URL limpia del producto en la tienda (sin parámetros de afiliado). La pasada diaria la usa para revisar stock y precio con `herramientas/revisar-tiendas.js`.
- `knasta`: URL de la ficha del producto en Knasta (knasta.cl/detail/<tienda>/<id>). La pasada diaria la usa para revisar cada día stock y precio de todas las vigentes.
- `vence`: cuando pasa, la oferta desaparece sola de la web y, dentro de la hora, su mensaje en Telegram se edita como vencido (tachado, sin link a la tienda).
- Para extender una oferta que se volvió a verificar, basta cambiar su `vence`.
- Para retirar una oferta antes (subió de precio, se agotó), basta sacarla de `ofertas.json`: el mensaje del canal queda como "Ya no está a este precio".
- Si una oferta vuelve con otro precio, usar un `id` nuevo para que se publique de nuevo.
- Una oferta vencida, sin link o sin precios no se muestra.

## Telegram

`scripts/telegram.py` + `.github/workflows/telegram.yml`. Se ejecuta cuando cambia `ofertas.json` (publica Pillé nuevas y da de baja) y cada hora (solo bajas). `publicadas.json` es el registro de mensajes publicados; lo escribe el bot, no editarlo a mano. Antes de subir cambios: `git pull --rebase`.

## Herramientas

- `herramientas/knasta-lote.js`: análisis de precios en lote desde una pestaña de Knasta (instrucciones dentro del archivo).
- `herramientas/demanda.json`: mapa de demanda del mes: qué buscar en Knasta según temporada, demanda y comisión. Decide dónde buscar, nunca el veredicto.

## Medición

Con `analitica` en `config.js` (código de GoatCounter), la web cuenta sin cookies: visitas, `clic/<categoría>/<veredicto>/<id>`, `busqueda/<término>` y `busqueda-sin-resultado/<término>`.

## Automatizaciones en GitHub (Actions)

| Flujo | Cuándo | Qué hace |
|---|---|---|
| Publicar en Telegram (`telegram.yml`) | al cambiar `ofertas.json` y cada hora | Publica las Pillé nuevas y da de baja las vencidas |
| Mantención del sitio (`mantencion.yml`) | al cambiar `ofertas.json` y cada día ~8:23 | Vigilante de links y fotos (`scripts/sitio.py vigilar`): saca ofertas con link caído y abre un aviso en GitHub (Issues) si algo falla o la pasada diaria no corrió. Genera `o/<id>.html` (vista previa al compartir), `sitemap.xml` y `robots.txt` |
| Pilladas de la semana (`semanal.yml`) | viernes ~12:07 | Publica en Telegram las 5 mejores Pillé y una "Mejor esperar" |
| Informe de la web (`medicion.yml`) | todos los días ~7:17 (últimos 7 días) | Lee GoatCounter y deja `herramientas/medicion-semanal.json` |
| API de Mercado Libre (`ml-api.yml`) | cada día ~6:41 | Mantiene vivo el acceso (cifrado); inactivo hasta que Mercado Libre apruebe la aplicación |

Falabella bloquea las revisiones automáticas desde GitHub: el vigilante solo puede comprobar los links de Mercado Libre; los de Falabella se revisan en la pasada diaria con el navegador.

## Guías y categorías

`scripts/guias.py` genera `guias/<slug>.html`, `categoria/<slug>.html` y `guias.html` a partir de `herramientas/guias.json` y las ofertas vigentes (con las ofertas escritas en el HTML, para que Google las lea). Corre en "Mantención del sitio". Para agregar una guía nueva basta sumar un objeto en `herramientas/guias.json` (slug, título, texto, filtro por precio, categorías, colecciones o palabras del nombre).
