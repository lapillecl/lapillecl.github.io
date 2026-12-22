"""Genera las guías permanentes y las páginas por categoría de La Pillé.

  python scripts/guias.py   -> guias/<slug>.html, categoria/<slug>.html, guias.html y añade todo a sitemap.xml

Las páginas salen con las ofertas escritas en el HTML (Google las lee completas). Se regeneran cada vez que cambia
ofertas.json y una vez al día (flujo "Mantención del sitio"). Configuración: herramientas/guias.json.
"""
import html, json, os, re, shutil, unicodedata
from datetime import datetime, timedelta, timezone

SITIO = os.environ.get("SITIO", "https://lapille.cl").rstrip("/")
AHORA = datetime.now(timezone.utc)
HOY_CL = (AHORA - timedelta(hours=3))
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
e = lambda s: html.escape(str(s), quote=True)


def slug(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def pesos(n):
    return "$" + f"{int(round(float(n))):,}".replace(",", ".")


def vigente(o):
    try:
        return datetime.fromisoformat(str(o.get("vence")).replace("Z", "+00:00")) > AHORA
    except ValueError:
        return True


def ver(o):
    v = o.get("veredicto") or "compra"
    return v if v in ("compra", "buen-precio", "espera") else "compra"


def pct(o):
    h = float(o.get("habitual") or 0)
    return (h - float(o.get("precio") or 0)) / h if h > 0 else 0


def analitica():
    try:
        m = re.search(r'analitica:\s*"([a-z0-9-]*)"', open("config.js", encoding="utf-8").read())
        return m.group(1) if m else ""
    except FileNotFoundError:
        return ""


IC = {
    "ella": ["M12 14v7M9 18c1.5 0 3 1 3 3M15 17c-1.5 0-3 1.5-3 4", "M12 4a2.5 2.5 0 0 1 2.5 2.5A2.5 2.5 0 0 1 17 9a2.5 2.5 0 0 1-2.5 2.5A2.5 2.5 0 0 1 12 14a2.5 2.5 0 0 1-2.5-2.5A2.5 2.5 0 0 1 7 9a2.5 2.5 0 0 1 2.5-2.5A2.5 2.5 0 0 1 12 4z", "M12 8.2a.8.8 0 1 0 0 1.6a.8.8 0 1 0 0-1.6z"],
    "el": ["M5 9h11v6a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z", "M16 11h1.5a2 2 0 0 1 0 4H16", "M8 3c-.8 1 .8 2 0 3M12 3c-.8 1 .8 2 0 3"],
    "ninos": ["M12 7a6 6 0 1 0 0 12a6 6 0 1 0 0-12z", "M7.6 9.2a2.3 2.3 0 1 1 2.3-3.6M16.4 9.2a2.3 2.3 0 1 0-2.3-3.6", "M10 12h.01M14 12h.01M10.5 15.2c.9.7 2.1.7 3 0"],
    "teen": ["M4 15v-3a8 8 0 0 1 16 0v3", "M4 15a2 2 0 0 1 2-2h1v6H6a2 2 0 0 1-2-2z", "M20 15a2 2 0 0 0-2-2h-1v6h1a2 2 0 0 0 2-2z"],
    "abuelos": ["M6 11V8a3 3 0 0 1 3-3h6a3 3 0 0 1 3 3v3", "M4 12a2 2 0 0 1 4 0v2h8v-2a2 2 0 0 1 4 0v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z", "M7 18v2M17 18v2"],
    "casa": ["M4 11l8-6l8 6", "M6 10v9h12v-9", "M10 19v-5h4v5"],
    "precio": ["M3 12V5a2 2 0 0 1 2-2h7l9 9l-9 9z", "M8 7.5h.01", "M10.5 14.5l4-4"],
    "calor": ["M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8z", "M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"],
    "clases": ["M7 8V6a5 5 0 0 1 10 0v2", "M5 8h14a1 1 0 0 1 1 1v9a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3V9a1 1 0 0 1 1-1z", "M9 13h6"],
    "regalo": ["M4 11h16v9H4z", "M3 7h18v4H3z", "M12 7v13M12 7c-1.5-2.5-5-3-5-.8S10 7 12 7c2 0 5 .2 5-.8S13.5 4.5 12 7"],
    "zapas": ["M3 17h18v2H3z", "M3 17V9l4 1 2 2 4 1 6 1a2 2 0 0 1 2 2v1", "M9 12l1-2M12 13l1-2"],
}


def icono(k, tam):
    return (f'<svg aria-hidden="true" width="{tam}" height="{tam}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
            f'stroke-linecap="round" stroke-linejoin="round">' + "".join(f'<path d="{d}"/>' for d in IC.get(k, [])) + "</svg>")


RANGOS = [("p1", "Bajo $20 mil", 0, 19999), ("p2", "$20 – 50 mil", 20000, 50000), ("p3", "$50 – 100 mil", 50001, 100000), ("p4", "Más de $100 mil", 100001, 10 ** 12)]
CORAZON = '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M12 20s-7-4.4-9.2-8.6C1.3 8.3 3.2 5 6.5 5c2 0 3.3 1.1 4.1 2.3h2.8C14.2 6.1 15.5 5 17.5 5c3.3 0 5.2 3.3 3.7 6.4C19 15.6 12 20 12 20z"/></svg>'
# Filtro por presupuesto, «ver más» y corazón de la lista de deseos (misma lista que la portada: localStorage lapille_lista)
SCRIPT_LANDING = """<script>(function(){var K="lapille_lista",P=24,rg="",lim=P;function L(){try{var v=JSON.parse(localStorage.getItem(K)||"[]");return Array.isArray(v)?v:[]}catch(e){return[]}}
function S(v){try{localStorage.setItem(K,JSON.stringify(v.slice(0,40)))}catch(e){}}
var cs=[].slice.call(document.querySelectorAll("#guia-grid .card")),mas=document.getElementById("guia-mas");
function pinta(){var n=0,t=0;cs.forEach(function(c){var ok=!rg||c.getAttribute("data-rango")===rg;if(ok)t++;var ver=ok&&n<lim;if(ver)n++;c.hidden=!ver});if(mas){mas.hidden=t<=n;mas.textContent="Ver más ("+(t-n)+")"}}
document.querySelectorAll("[data-rango-btn]").forEach(function(b){b.addEventListener("click",function(){var v=b.getAttribute("data-rango-btn");rg=rg===v?"":v;lim=P;document.querySelectorAll("[data-rango-btn]").forEach(function(x){x.setAttribute("aria-pressed",String(x.getAttribute("data-rango-btn")===rg))});pinta()})});
if(mas)mas.addEventListener("click",function(){lim+=P;pinta()});
var l=L();document.querySelectorAll("[data-wish]").forEach(function(w){w.setAttribute("aria-pressed",String(l.indexOf(w.getAttribute("data-wish"))>=0));w.addEventListener("click",function(){var v=L(),id=w.getAttribute("data-wish"),i=v.indexOf(id);if(i>=0)v.splice(i,1);else v.push(id);S(v);w.setAttribute("aria-pressed",String(i<0));var n=document.getElementById("guia-lista-n");if(n)n.textContent=v.length})});
var n=document.getElementById("guia-lista-n");if(n)n.textContent=l.length;pinta()})();</script>"""


def rango(o):
    p = float(o.get("precio", 0))
    return next((k for k, _, a, b in RANGOS if a <= p <= b), "p4")


def coincide(o, f):
    if ver(o) not in f.get("veredictos", ["compra", "buen-precio"]):
        return False
    if f.get("precioMax") and float(o.get("precio", 0)) > f["precioMax"]:
        return False
    criterios = [k for k in ("categorias", "colecciones", "palabras") if f.get(k)]
    if not criterios:
        return True
    nombre = o.get("nombre", "").lower()
    return (o.get("categoria") in f.get("categorias", [])
            or any(c in o.get("colecciones", []) for c in f.get("colecciones", []))
            or any(p in nombre for p in f.get("palabras", [])))


def orden(lista):
    return sorted(lista, key=lambda o: (ver(o) != "compra", -pct(o)))


def tarjeta(o, origen):
    v = ver(o)
    etiqueta = {"compra": ("🔥 Pillé", "tag-pille"), "buen-precio": ("Buen precio", "tag-ok"), "espera": ("Mejor esperar", "tag-real")}[v]
    frase = {"compra": "Compra.", "buen-precio": "Buen precio.", "espera": "Espérate."}[v]
    clase = {"compra": "v-buy", "buen-precio": "v-ok", "espera": "v-wait"}[v]
    ahorro = float(o.get("habitual", 0)) - float(o.get("precio", 0))
    foto = o.get("foto", "")
    img = (f'<img src="{e(foto)}" alt="{e(o.get("nombre", ""))}" loading="lazy" referrerpolicy="no-referrer" width="400" height="300" onerror="this.remove()">'
           if foto.startswith("https://") else f'<span class="ph">{e(o.get("categoria", ""))}</span>')
    boton = "btn-accent" if v == "compra" else ("btn-ink" if v == "buen-precio" else "btn-line")
    wid = re.sub(r"[^\w-]", "", str(o["id"]))
    return f"""<article class="card" id="o-{e(o['id'])}" data-rango="{rango(o)}">
<div class="card-img">{img}<span class="tag {etiqueta[1]}">{e(etiqueta[0])}</span><button type="button" class="wish" data-wish="{e(wid)}" aria-pressed="false" aria-label="Agregar a mi lista de deseos">{CORAZON}</button></div>
<div class="card-body">
<div class="head"><div class="meta"><b>{e(o.get('categoria', ''))}</b></div>
<h3 class="name">{e(o.get('nombre', ''))}</h3>
<div><div class="price">{pesos(o.get('precio', 0))}</div><div class="save">{('Ahorras ' + pesos(ahorro) + ' vs. su precio habitual') if ahorro > 0 else 'Está en su precio habitual'}</div></div></div>
<div class="verdict {clase}"><span><strong>{frase}</strong> {e(o.get('porque', ''))}</span></div>
<div class="actions"><a class="btn {boton}" href="{e(o.get('link', ''))}" target="_blank" rel="sponsored nofollow noopener" data-clic="{e(origen)}/{e(o['id'])}">Ver oferta ↗</a></div>
</div></article>"""


def pagina(titulo, h1, descripcion, intro, ofertas, ruta, origen, extra="", g=None):
    contenido, faq_ld = contenido_guia(g or {})
    fecha = f"{HOY_CL.day} de {MESES[HOY_CL.month - 1]} de {HOY_CL.year}"
    gc = analitica()
    script_gc = f'<script data-goatcounter="https://{gc}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>' if gc else ""
    ui = (g or {}).get("ui")
    if ofertas and ui:
        chips = "".join(f'<button type="button" class="chip chip-sq" data-rango-btn="{k}" aria-pressed="false">{e(t)} <small>{n}</small></button>'
                        for k, t, n in ((k, t, sum(1 for o in ofertas if rango(o) == k)) for k, t, _, _ in RANGOS) if n)
        cuerpo = (f'<div class="guia-filtro"><span class="pagos-label">¿Cuánto quieres gastar?</span><div class="chips">{chips}</div></div>\n'
                  f'<div class="grid" id="guia-grid">\n' + "\n".join(tarjeta(o, origen) for o in ofertas) +
                  '\n</div>\n<div class="mas-wrap"><button type="button" class="btn btn-line" id="guia-mas" hidden>Ver más</button></div>')
    elif ofertas:
        cuerpo = f'<p class="muted">{len(ofertas)} {"oferta vigente" if len(ofertas) == 1 else "ofertas vigentes"} · actualizado el {fecha}</p>\n<div class="grid">\n' + "\n".join(tarjeta(o, origen) for o in ofertas) + "\n</div>"
    else:
        cuerpo = f'<div class="empty"><strong>Hoy no hay ofertas que pasen nuestra revisión en esta guía.</strong>La actualizamos todos los días. Mientras, mira <a href="{SITIO}/">todas las ofertas vigentes</a> o únete al <a href="https://t.me/lapillecl">canal de Telegram</a>.</div>'
    lista_ld = {"@context": "https://schema.org", "@type": "ItemList", "name": h1, "numberOfItems": len(ofertas),
                "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": o.get("nombre", "")} for i, o in enumerate(ofertas[:30])]}
    return f"""<!doctype html>
<html lang="es-CL">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)} · La Pillé</title>
<meta name="description" content="{e(descripcion)}">
<link rel="canonical" href="{SITIO}/{ruta}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="La Pillé">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(descripcion)}">
<meta property="og:url" content="{SITIO}/{ruta}">
<meta property="og:image" content="{SITIO}/compartir-v2.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23141B2D'/%3E%3Cpath d='M14 40h36' stroke='%239FD6B3' stroke-width='8' stroke-linecap='round'/%3E%3Ccircle cx='20' cy='40' r='7' fill='%23fff'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap">
<link rel="stylesheet" href="{SITIO}/estilos.css?v=20261221c">
<script type="application/ld+json">{json.dumps(lista_ld, ensure_ascii=False)}</script>{faq_ld}
{script_gc}
</head>
<body>
{HEADER}
<main>
<section class="wrap block">
<nav class="muted" aria-label="Ruta"><a href="{SITIO}/">Inicio</a> › {('<a href="' + SITIO + '/guias.html">Guías</a> › ' + e(h1)) if ruta != "guias.html" else "Guías"}</nav>
{cabecera(h1, intro, ofertas, fecha, ui)}
{cuerpo}
{contenido}
{lista_cta() if ui else ""}
{extra}
<p style="margin-top:8px"><a class="btn btn-line" href="{SITIO}/">Ver todas las ofertas</a></p>
</section>
</main>
{FOOTER}
{SCRIPT_LANDING if ui else ""}
<script>document.addEventListener("click",function(ev){{var a=ev.target.closest("a[data-clic]");if(a&&window.goatcounter&&window.goatcounter.count){{window.goatcounter.count({{path:"clic/"+a.getAttribute("data-clic"),title:a.closest("article").querySelector(".name").textContent,event:true}});}}}});</script>
</body>
</html>
"""


HEADER = f"""<header class="top"><div class="wrap top-row">
<a href="{SITIO}/" class="brand" aria-label="La Pillé, inicio"><span class="logo" aria-hidden="true"><i></i></span><span class="brand-name">La Pillé</span></a>
<nav class="nav" aria-label="Principal"><a href="{SITIO}/#ofertas">Ofertas de hoy</a><a href="{SITIO}/guias.html">Guías de regalo</a><a href="{SITIO}/tendencias.html">Lo más buscado</a></nav>
<a href="{SITIO}/lista.html" class="btn-lista" style="margin-left:auto"><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="#E0245E"><path d="M12 20s-7-4.4-9.2-8.6C1.3 8.3 3.2 5 6.5 5c2 0 3.3 1.1 4.1 2.3h2.8C14.2 6.1 15.5 5 17.5 5c3.3 0 5.2 3.3 3.7 6.4C19 15.6 12 20 12 20z"/></svg>Mi lista</a>
<a href="https://t.me/lapillecl" class="btn btn-ink btn-canal" target="_blank" rel="noopener"><span>Únete al canal</span></a>
</div></header>"""

FOOTER = f"""<footer class="foot"><div class="wrap foot-row"><div><span class="brand-name brand-sm">La Pillé</span><p>La Pillé es un sitio independiente y no representa a ninguna tienda. Los precios pueden cambiar en la tienda en cualquier momento.</p></div><nav class="foot-nav" aria-label="Pie de página"><a href="{SITIO}/tendencias.html">Tendencias</a><a href="{SITIO}/guias.html">Guías</a><a href="{SITIO}/calendario-de-ofertas.html">Calendario de ofertas</a><a href="{SITIO}/cyberday.html">CyberDay</a><a href="{SITIO}/como-saber-si-un-descuento-es-real.html">¿Descuento real?</a><a href="{SITIO}/como-verificamos.html">Cómo verificamos</a><a href="{SITIO}/terminos.html">Términos</a></nav></div></footer>
<nav class="tabbar" aria-label="Secciones"><a href="{SITIO}/#ofertas"><svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11l8-7 8 7v9H4z"/></svg>Ofertas</a><a href="{SITIO}/guias.html"><svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="8" width="18" height="13" rx="2"/><path d="M12 8v13M3 12h18"/></svg>Guías</a><a href="{SITIO}/tendencias.html"><svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 18l5-6 4 3 7-9"/><path d="M15 6h5v5"/></svg>Lo más buscado</a><a href="{SITIO}/lista.html" class="lista"><svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="#E0245E"><path d="M12 20s-7-4.4-9.2-8.6C1.3 8.3 3.2 5 6.5 5c2 0 3.3 1.1 4.1 2.3h2.8C14.2 6.1 15.5 5 17.5 5c3.3 0 5.2 3.3 3.7 6.4C19 15.6 12 20 12 20z"/></svg>Mi lista</a></nav>"""


def contenido_guia(g):
    """Texto fijo de la guía (secciones + preguntas frecuentes), para que la página no dependa solo de las ofertas."""
    partes = []
    for sec in g.get("secciones", []):
        partes.append(f'<h2 class="h2" style="margin-top:20px">{e(sec["h2"])}</h2>' + "".join(f'<p style="max-width:70ch;color:var(--ink-2);font-size:16px;margin:8px 0 0">{p}</p>' for p in sec["p"]))
    faq = g.get("faq", [])
    if faq:
        partes.append('<h2 class="h2" style="margin-top:20px">Preguntas frecuentes</h2>' + "".join(
            f'<details class="faq" style="max-width:70ch;border-bottom:1px solid var(--line, #E6E8EE);padding:12px 0"><summary style="font-weight:700;cursor:pointer;font-size:16px">{e(q["p"])}</summary><p style="color:var(--ink-2);margin:8px 0 0">{q["r"]}</p></details>' for q in faq))
    ld = ""
    if faq:
        ld = '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q["p"], "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", q["r"])}} for q in faq]}, ensure_ascii=False) + "</script>"
    return "\n".join(partes), ld


def temporada(g):
    """Entre el 15 de noviembre y el 25 de diciembre usa los textos de Navidad de la guía (si los trae)."""
    md = HOY_CL.strftime("%m-%d")
    if g.get("navidad") and "11-15" <= md <= "12-25":
        return {**g, **g["navidad"]}
    return g


def cabecera(h1, intro, ofertas, fecha, ui):
    if not ui:
        return (f'<h1 class="h2 h2-lg">{e(h1)}</h1>\n<p style="max-width:70ch;color:var(--ink-2);font-size:17px;margin:0">{e(intro)}</p>\n'
                f'<p class="muted" style="margin:0">Cómo lo hacemos: comparamos el precio de hoy con su historial de 90 días. <strong>Pillé</strong> = el mejor momento para comprar; <strong>Buen precio</strong> = conviene si lo necesitas. <a href="{SITIO}/como-verificamos.html">Cómo verificamos</a>.</p>')
    n = len(ofertas)
    cuenta = f'{n} {"oferta" if n == 1 else "ofertas"} con descuento revisado · actualizado el {fecha}' if n else f"Actualizado el {fecha}"
    return f"""<header class="landing s-{e(ui['ic'])}">
<div class="landing-txt"><span class="kick">¿Para quién es?</span><h1>{e(h1)}</h1><p class="landing-intro">{e(intro)}</p>
<p class="landing-n">{cuenta}</p>
<p class="landing-leyenda"><span class="tag tag-pille">🔥 Pillé</span> el mejor momento para comprar <span class="tag tag-ok">Buen precio</span> conviene si lo necesitas · <a href="{SITIO}/como-verificamos.html">Cómo verificamos</a></p></div>
<span class="landing-ic">{icono(ui['ic'], 64)}</span>
</header>"""


def lista_cta():
    return f"""<div class="landing-cta"><div><strong>¿Te ayudan a elegir? Arma una lista y compártela</strong>
<p>Toca el corazón en lo que te guste y mándala por WhatsApp a quien te va a regalar o a quienes regalan contigo.</p></div>
<a class="btn" href="{SITIO}/lista.html"><span>Ver mi lista (<span id="guia-lista-n">0</span>)</span></a></div>"""


def otras_landing(cfg, actual, cuentas):
    t = "".join(
        f'<a class="seg s-{e(g["ui"]["ic"])}" href="{SITIO}/guias/{g["slug"]}.html"><span class="seg-ic">{icono(g["ui"]["ic"], 34)}</span>'
        f'<span class="seg-txt"><span class="seg-name">{e(g["ui"]["corto"])}</span><span class="seg-desc">{e(g["ui"]["desc"])}</span>'
        f'<span class="seg-n">{cuentas.get(g["slug"], 0)} ofertas →</span></span></a>'
        for g in cfg["guias"] if g["slug"] != actual and g.get("ui") and cuentas.get(g["slug"], 0) >= 6)
    return f'<h2 class="h2" style="margin-top:20px">¿Para quién más?</h2><div class="segs">{t}</div>' if t else ""


def otras_guias(cfg, actual):
    links = [f'<a class="chip" href="{SITIO}/guias/{g["slug"]}.html">{e(g["h1"])}</a>' for g in cfg["guias"] if g["slug"] != actual]
    return '<h2 class="h2" style="margin-top:12px">Otras guías</h2><div class="chips">' + "".join(links) + "</div>"


def main():
    cfg = json.load(open("herramientas/guias.json", encoding="utf-8"))
    ofertas = [o for o in json.load(open("ofertas.json", encoding="utf-8")) if vigente(o) and o.get("id") and o.get("link")]
    for d in ("guias", "categoria"):
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d)
    rutas = []
    resumen = []
    listas = {g["slug"]: orden([o for o in ofertas if coincide(o, g["filtro"])]) for g in cfg["guias"]}
    cuentas = {k: len(v) for k, v in listas.items()}
    for g in cfg["guias"]:
        g = temporada(g)
        lista = listas[g["slug"]]
        ruta = f"guias/{g['slug']}.html"
        otras = otras_landing(cfg, g["slug"], cuentas) if g.get("ui") else otras_guias(cfg, g["slug"])
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(pagina(g["titulo"], g["h1"], g["descripcion"], g["intro"], lista, ruta, "guia/" + g["slug"], otras, g))
        rutas.append(ruta)
        resumen.append((g["h1"], ruta, len(lista)))
    cats = []
    for cat, desc in cfg["categorias"].items():
        lista = orden([o for o in ofertas if o.get("categoria") == cat and ver(o) != "espera"])
        ruta = f"categoria/{slug(cat)}.html"
        with open(ruta, "w", encoding="utf-8") as f:
            titulo, h1 = cfg.get("titulosCategoria", {}).get(cat, [f"{cat} en oferta real", cat])
            f.write(pagina(titulo, h1, desc, desc + " Revisamos cada precio contra lo que costó los últimos 90 días: si el descuento es real, aparece; si no, no.", lista, ruta, "categoria/" + slug(cat)))
        rutas.append(ruta)
        cats.append((cat, ruta, len(lista)))

    # Índice de guías
    tarjetas = "".join(
        f'<a class="coll coll-dark" href="{SITIO}/{r}"><span class="coll-name">{e(t)}</span><span class="coll-count">{n} {"oferta" if n == 1 else "ofertas"}</span></a>'
        for t, r, n in resumen)
    chips = "".join(f'<a class="chip" href="{SITIO}/{r}">{e(c)} ({n})</a>' for c, r, n in cats if n)
    extra = f'<div class="collections">{tarjetas}</div><h2 class="h2" style="margin-top:16px">Por categoría</h2><div class="chips">{chips}</div>'
    indice = pagina("Guías de compra con descuentos reales", "Guías de compra",
                    "Guías de regalos y compras con descuentos verificados con su historial de precios: Navidad, regalos para él, para ella, niños, zapatillas y más.",
                    "Guías que se actualizan todos los días con las ofertas que pasan nuestra revisión. Elige una ocasión o una categoría.",
                    [], "guias.html", "guias", extra)
    # en el índice no queremos el aviso de "sin ofertas"
    indice = re.sub(r'<div class="empty">.*?</div>', "", indice, flags=re.S)
    with open("guias.html", "w", encoding="utf-8") as f:
        f.write(indice)
    rutas.insert(0, "guias.html")

    # Añadir al mapa del sitio
    if os.path.exists("sitemap.xml"):
        sm = open("sitemap.xml", encoding="utf-8").read()
        sm = re.sub(r"  <url><loc>[^<]*/(guias|categoria)[^<]*</loc>.*?</url>\n", "", sm)
        hoy = AHORA.strftime("%Y-%m-%d")
        nuevas = "".join(f"  <url><loc>{SITIO}/{r}</loc><lastmod>{hoy}</lastmod><changefreq>daily</changefreq><priority>{'0.8' if r.startswith('guias') else '0.6'}</priority></url>\n" for r in rutas)
        sm = sm.replace("</urlset>", nuevas + "</urlset>")
        open("sitemap.xml", "w", encoding="utf-8").write(sm)
    for t, r, n in resumen + cats:
        print(f"{n:3d}  {r}")


if __name__ == "__main__":
    main()
