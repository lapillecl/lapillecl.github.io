"""Genera los artículos permanentes (SEO) de La Pillé con el encabezado y pie del sitio.

  python scripts/articulos.py   -> calendario-de-ofertas.html, cyberday.html

El texto vive aquí. Al cambiar fechas (ej. cuando la CCS confirme el CyberDay 2027), editar ARTICULOS y volver a correr.
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
from guias import HEADER, FOOTER, SITIO, analitica, e  # noqa: E402

HOY = "2026-12-13"


def faq_html(faq):
    return '<h2>Preguntas frecuentes</h2>' + "".join(
        f'<details class="faq" style="border-bottom:1px solid #E6E8EE;padding:12px 0"><summary style="font-weight:700;cursor:pointer;font-size:16px">{e(q)}</summary><p style="margin:8px 0 0">{r}</p></details>'
        for q, r in faq)


def pagina(a):
    url = f"{SITIO}/{a['ruta']}"
    gc = analitica()
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": a["h1"], "inLanguage": "es-CL", "datePublished": a["publicado"],
           "dateModified": HOY, "author": {"@type": "Organization", "name": "La Pillé", "url": f"{SITIO}/"},
           "publisher": {"@type": "Organization", "name": "La Pillé", "logo": {"@type": "ImageObject", "url": f"{SITIO}/icono-512.png"}},
           "image": f"{SITIO}/compartir-v2.png", "mainEntityOfPage": url},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
              {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", r)}} for q, r in a["faq"]]}]
    return f"""<!doctype html>
<html lang="es-CL">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(a['titulo'])} · La Pillé</title>
<meta name="description" content="{e(a['descripcion'])}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="La Pillé">
<meta property="og:title" content="{e(a['titulo'])}">
<meta property="og:description" content="{e(a['descripcion'])}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITIO}/compartir-v2.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="apple-touch-icon" href="{SITIO}/icono-180.png">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23141B2D'/%3E%3Cpath d='M14 40h36' stroke='%239FD6B3' stroke-width='8' stroke-linecap='round'/%3E%3Ccircle cx='20' cy='40' r='7' fill='%23fff'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap">
<link rel="stylesheet" href="{SITIO}/estilos.css?v=20261221b">
<style>.tabla{{width:100%;border-collapse:collapse;margin:12px 0;font-size:15px}}.tabla th,.tabla td{{text-align:left;padding:10px 8px;border-bottom:1px solid #E6E8EE;vertical-align:top}}.tabla th{{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:#5B6478}}.tabla td:first-child{{font-weight:800;white-space:nowrap}}.box{{background:#E4F4EA;border-radius:16px;padding:16px 18px;margin:14px 0}}</style>
{''.join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False) + '</script>' for x in ld)}
{f'<script data-goatcounter="https://{gc}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>' if gc else ''}
</head>
<body>
{HEADER}
<main class="page">
<p class="muted"><a href="{SITIO}/">Inicio</a> › Guía</p>
<h1>{e(a['h1'])}</h1>
{a['cuerpo']}
{faq_html(a['faq'])}
<p style="margin-top:24px"><a class="btn btn-accent" href="{SITIO}/">Ver las ofertas de hoy</a> <a class="btn btn-line" href="{SITIO}/guias.html">Guías de regalo</a> <a class="btn btn-line" href="https://t.me/lapillecl" target="_blank" rel="noopener">Canal de Telegram</a></p>
<p class="muted">Actualizado el 13 de diciembre de 2026.</p>
</main>
{FOOTER}
</body>
</html>
"""


CALENDARIO = {
    "ruta": "calendario-de-ofertas.html", "publicado": HOY,
    "titulo": "Calendario de ofertas en Chile 2027: cuándo conviene comprar cada cosa",
    "h1": "Calendario de ofertas en Chile: cuándo conviene comprar cada cosa",
    "descripcion": "Las fechas de descuentos en Chile mes a mes (CyberDay, CyberMonday, Black Friday, Día de la Madre, Día del Niño, Navidad) y qué conviene comprar en cada una.",
    "cuerpo": """<p><strong>En corto:</strong> en Chile hay tres grandes eventos de descuentos al año: el <strong>CyberDay</strong> (junio), el <strong>CyberMonday</strong> (octubre) y el <strong>Black Friday</strong> (fines de noviembre). Además, cada fecha de regalos (Día de la Madre, del Padre, del Niño y Navidad) mueve los precios. La clave es comprar en el momento justo y comparar siempre con el historial de precios, no con el cartel de descuento.</p>

<h2>Las fechas mes a mes</h2>
<table class="tabla">
<tr><th>Mes</th><th>Qué pasa</th><th>Qué suele convenir</th></tr>
<tr><td>Enero</td><td>Liquidaciones después de Navidad y de verano.</td><td>Ropa y calzado de temporada, juguetes que sobraron de Navidad.</td></tr>
<tr><td>Feb–Mar</td><td>Vuelta a clases.</td><td>Útiles, mochilas y notebooks. Mucha demanda: compara antes de comprar.</td></tr>
<tr><td>Mayo</td><td>Día de la Madre (segundo domingo de mayo; en 2027 es el <strong>9 de mayo</strong>).</td><td>Belleza y perfumes, pero ojo: suben las semanas previas.</td></tr>
<tr><td>Junio</td><td><a href="cyberday.html">CyberDay</a> (en 2026 fue del 1 al 3 de junio) y Día del Padre (tercer domingo de junio; en 2027 es el <strong>20 de junio</strong>).</td><td>Tecnología, electro, hogar y zapatillas. Buen momento para adelantar regalos.</td></tr>
<tr><td>Agosto</td><td>Día del Niño (segundo domingo de agosto; en 2027 es el <strong>8 de agosto</strong>).</td><td>Juguetes: suben antes de la fecha, así que conviene comprarlos en el CyberDay.</td></tr>
<tr><td>Septiembre</td><td>Fiestas Patrias.</td><td>Lo del asado y el aire libre sube; cómpralo antes.</td></tr>
<tr><td>Octubre</td><td>CyberMonday (en 2026 fue del 5 al 7 de octubre).</td><td>El mejor momento para adelantar los regalos de Navidad.</td></tr>
<tr><td>Noviembre</td><td>Black Friday (en 2026 fue del 27 al 30 de noviembre, online y en tiendas).</td><td>Tecnología, zapatillas y regalos de Navidad.</td></tr>
<tr><td>Diciembre</td><td>Navidad.</td><td>Los precios suben y los despachos se alargan: compra en la primera quincena.</td></tr>
</table>
<p class="muted">Las fechas de los eventos Cyber y del Black Friday las confirma la Cámara de Comercio de Santiago (CCS) unas semanas antes de cada evento. Actualizaremos esta página cuando se anuncien las de 2027.</p>

<h2>La regla de oro: el evento no garantiza el descuento</h2>
<p>En los eventos de descuentos también hay precios inflados: productos que suben días antes para después aparecer «rebajados». Un producto puede estar más barato un martes cualquiera que en pleno Cyber. Por eso, compara siempre el precio de hoy con lo que costó los últimos 90 días. Te explicamos cómo en <a href="como-saber-si-un-descuento-es-real.html">cómo saber si un descuento es real</a>.</p>

<h2>Cómo prepararte para cada fecha</h2>
<ol>
<li><strong>Arma tu lista con tiempo.</strong> Dos o tres semanas antes, anota lo que quieres comprar. Puedes usar tu <a href="lista.html">lista de deseos</a> de La Pillé.</li>
<li><strong>Anota el precio de hoy.</strong> Así sabrás si el «descuento» del evento es real.</li>
<li><strong>Revisa el precio final.</strong> Con despacho, cupones y precio con tarjeta incluidos.</li>
<li><strong>No compres por apuro.</strong> Si el precio no está bajo su precio habitual, no es una oferta, aunque el cartel diga lo contrario.</li>
</ol>
<div class="box"><strong>Nosotros lo revisamos por ti.</strong> Todos los días publicamos solo las ofertas que pasan nuestra revisión de historial, y en los eventos te mandamos las mejores al <a href="https://t.me/lapillecl">canal de Telegram</a>.</div>""",
    "faq": [
        ("¿Cuál es el mejor mes para comprar tecnología en Chile?", "Junio (CyberDay), octubre (CyberMonday) y fines de noviembre (Black Friday) son los momentos con más descuentos en tecnología. Aun así, revisa el historial de precios: no todos los descuentos del evento son reales."),
        ("¿Qué conviene más, el CyberDay o el Black Friday?", "Depende del producto. Lo que importa no es el evento, sino que el precio de ese día esté bajo su precio habitual de los últimos meses."),
        ("¿Cuándo conviene comprar los regalos de Navidad?", "Lo ideal es adelantarlos en el CyberMonday de octubre o el Black Friday de noviembre. En diciembre los precios suben y los despachos se alargan."),
        ("¿Cuándo se confirman las fechas del CyberDay, CyberMonday y Black Friday?", "Las confirma la Cámara de Comercio de Santiago (CCS), normalmente algunas semanas antes de cada evento."),
    ],
}

CYBERDAY = {
    "ruta": "cyberday.html", "publicado": HOY,
    "titulo": "CyberDay 2027 en Chile: cuándo es y cómo saber si el descuento es real",
    "h1": "CyberDay 2027 en Chile: cuándo es y cómo aprovecharlo",
    "descripcion": "Cuándo es el CyberDay 2027 en Chile, cuánto dura y cómo saber si los descuentos son reales antes de comprar. Checklist para prepararte.",
    "cuerpo": """<p><strong>En corto:</strong> la Cámara de Comercio de Santiago (CCS) todavía no confirma la fecha del <strong>CyberDay 2027</strong>. Suele ser a fines de mayo o comienzos de junio: <strong>en 2026 fue del lunes 1 al miércoles 3 de junio</strong>, desde las 00:00 del primer día hasta las 23:59 del último. Actualizaremos esta página apenas se anuncie la fecha.</p>

<h2>¿Qué es el CyberDay?</h2>
<p>Es el evento de compras online más grande de Chile. Lo organiza la CCS y dura tres días, en los que cientos de marcas publican descuentos solo por internet. En 2026 participaron más de 570 marcas. Los participantes oficiales aparecen en el sitio oficial del evento, cyber.cl.</p>
<p>Durante el año hay otros dos eventos parecidos: el <strong>CyberMonday</strong>, en octubre, y el <strong>Black Friday</strong>, a fines de noviembre, que también incluye tiendas físicas. Revisa todas las fechas en nuestro <a href="calendario-de-ofertas.html">calendario de ofertas</a>.</p>

<h2>El problema: los descuentos inflados</h2>
<p>En el CyberDay hay ofertas muy buenas, pero también productos que suben de precio las semanas previas para después aparecer con un gran porcentaje de descuento. El cartel dice −50%, pero el precio final es el mismo de siempre. La única forma de saberlo es comparar con el historial de precios. Te explicamos cómo en <a href="como-saber-si-un-descuento-es-real.html">cómo saber si un descuento es real</a>.</p>

<h2>Checklist para el CyberDay</h2>
<ol>
<li><strong>Dos o tres semanas antes:</strong> arma tu lista de lo que de verdad necesitas. Puedes usar tu <a href="lista.html">lista de deseos</a>.</li>
<li><strong>Anota el precio de hoy</strong> de cada producto, para comparar el día del evento.</li>
<li><strong>El día del evento:</strong> compara el precio con su historial de 90 días, no con el «precio antes».</li>
<li><strong>Revisa el precio final:</strong> despacho, cupones, precio con tarjeta y cuotas sin interés.</li>
<li><strong>Compra en tiendas oficiales</strong> y revisa la fecha de entrega y la política de cambios antes de pagar.</li>
</ol>
<div class="box"><strong>Durante el CyberDay revisamos los descuentos por ti.</strong> Únete al <a href="https://t.me/lapillecl">canal de Telegram</a> y te mandamos solo los que pasan nuestra revisión de historial.</div>""",
    "faq": [
        ("¿Cuándo es el CyberDay 2027?", "Todavía no tiene fecha oficial. La CCS suele anunciarla unas semanas antes. En 2026 fue del lunes 1 al miércoles 3 de junio."),
        ("¿Cuántos días dura el CyberDay?", "Tres días. En 2026 partió a las 00:00 del lunes 1 de junio y terminó a las 23:59 del miércoles 3 de junio."),
        ("¿Los descuentos del CyberDay son reales?", "Muchos sí, pero no todos: algunos productos suben antes del evento para mostrar un descuento mayor. Compara siempre con el historial de precios de los últimos 90 días."),
        ("¿Qué conviene comprar en el CyberDay?", "Tecnología, electrodomésticos, hogar y zapatillas suelen tener buenos descuentos. También es buen momento para adelantar regalos del Día del Padre y del Día del Niño."),
        ("¿Cuál es la diferencia entre el CyberDay y el CyberMonday?", "Son el mismo tipo de evento online, organizado por la CCS. El CyberDay es en junio y el CyberMonday en octubre."),
    ],
}

ARTICULOS = [CALENDARIO, CYBERDAY]


def main():
    for a in ARTICULOS:
        with open(a["ruta"], "w", encoding="utf-8") as f:
            f.write(pagina(a))
        print("ok", a["ruta"])


if __name__ == "__main__":
    main()
