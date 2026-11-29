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

- `categoria`: Tecnología, Hogar y cocina, Electrohogar, Zapatillas y deporte, Juguetes y niños, Gamer o Belleza.
- `veredicto`: `compra` (va a Ofertas de hoy) o `espera` (va a No caigas; acepta `tiendaDice`, por ejemplo "−59%").
- Una oferta vencida, sin link o sin precios no se muestra.
