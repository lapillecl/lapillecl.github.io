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
    return f"""<article class="card" id="o-{e(o['id'])}">
<div class="card-img">{img}<span class="tag {etiqueta[1]}">{e(etiqueta[0])}</span></div>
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
    if ofertas:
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
<link rel="stylesheet" href="{SITIO}/estilos.css?v=20261221b">
<script type="application/ld+json">{json.dumps(lista_ld, ensure_ascii=False)}</script>{faq_ld}
{script_gc}
</head>
<body>
{HEADER}
<main>
<section class="wrap block">
<nav class="muted" aria-label="Ruta"><a href="{SITIO}/">Inicio</a> › {('<a href="' + SITIO + '/guias.html">Guías</a> › ' + e(h1)) if ruta != "guias.html" else "Guías"}</nav>
<h1 class="h2 h2-lg">{e(h1)}</h1>
<p style="max-width:70ch;color:var(--ink-2);font-size:17px;margin:0">{e(intro)}</p>
<p class="muted" style="margin:0">Cómo lo hacemos: comparamos el precio de hoy con su historial de 90 días. <strong>Pillé</strong> = el mejor momento para comprar; <strong>Buen precio</strong> = conviene si lo necesitas. <a href="{SITIO}/como-verificamos.html">Cómo verificamos</a>.</p>
{cuerpo}
{contenido}
{extra}
<p style="margin-top:8px"><a class="btn btn-line" href="{SITIO}/">Ver todas las ofertas</a></p>
</section>
</main>
{FOOTER}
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
    for g in cfg["guias"]:
        g = temporada(g)
        lista = orden([o for o in ofertas if coincide(o, g["filtro"])])
        ruta = f"guias/{g['slug']}.html"
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(pagina(g["titulo"], g["h1"], g["descripcion"], g["intro"], lista, ruta, "guia/" + g["slug"], otras_guias(cfg, g["slug"]), g))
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
