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
