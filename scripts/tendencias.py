"""Genera tendencias.html: lo más buscado en Chile esta semana, con el veredicto de La Pillé al lado.

Datos: herramientas/tendencias.json (lo actualiza la pasada diaria los lunes) + ofertas vigentes de ofertas.json.
Corre en "Mantención del sitio" después de las guías.
"""
import json, os, sys, unicodedata
sys.path.insert(0, os.path.dirname(__file__))
from guias import e, pesos, vigente, ver, pct, analitica, SITIO, HOY_CL, MESES  # noqa: E402


def norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def senal(t):
    if t.get("fuente") == "google" and t.get("indice"):
        veces = t["indice"] / 100
        txt = (f"se busca {str(round(veces, 1)).replace('.', ',')} veces más que en un mes normal" if veces >= 1.3
               else "se busca más que en un mes normal" if veces > 1 else "búsquedas normales para la época")
        if t.get("vsAnio") and t["vsAnio"] >= 1.3:
            txt += f" · {str(round(t['vsAnio'], 1)).replace('.', ',')} veces más que hace un año"
        return txt, "Google Trends"
    return (t.get("detalle") or "en tendencia"), "Tendencias de Mercado Libre"


def mejor(ofertas, palabras):
    p = [norm(x) for x in palabras]
    cand = [o for o in ofertas if any(w in norm(o.get("nombre", "")) for w in p)]
    rango = {"compra": 0, "buen-precio": 1, "espera": 2}
    cand.sort(key=lambda o: (rango[ver(o)], -pct(o)))
    return cand


def fila(t, ofertas):
    txt, fuente = senal(t)
    cand = mejor(ofertas, t.get("palabras", [t["termino"]]))
    if cand:
        o = cand[0]
        v = ver(o)
        etiqueta = {"compra": ("🔥 Hoy está a buen precio", "v-buy"), "buen-precio": ("👍 Buen precio, no el mejor", "v-ok"), "espera": ("⏳ Mejor esperar", "v-wait")}[v]
        extra = f' <span class="muted">(+{len(cand) - 1} más)</span>' if len(cand) > 1 else ""
        detalle = f'<a href="{SITIO}/o/{e(o["id"])}.html">{e(o["nombre"])}</a> a <strong>{pesos(o["precio"])}</strong>{extra}'
    else:
        etiqueta = ("Sin oferta que pase nuestra revisión hoy", "v-none")
        detalle = '<span class="muted">Lo estamos mirando. Si aparece a buen precio, sale en la web y en el canal.</span>'
    return f"""<article class="trend">
<div class="trend-head"><h3 class="name">{e(t['termino'])}</h3><span class="muted">{e(txt)} · <em>{e(fuente)}</em></span></div>
<div class="verdict {etiqueta[1]}"><span><strong>{e(etiqueta[0])}.</strong> {detalle}</span></div>
</article>"""


def main():
    datos = json.load(open("herramientas/tendencias.json", encoding="utf-8"))
    ofertas = [o for o in json.load(open("ofertas.json", encoding="utf-8")) if vigente(o) and o.get("id")]
    filas = "\n".join(fila(t, ofertas) for t in datos["terminos"])
    gc = analitica()
    script_gc = f'<script data-goatcounter="https://{gc}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>' if gc else ""
    fecha = f"{HOY_CL.day} de {MESES[HOY_CL.month - 1]} de {HOY_CL.year}"
    titulo = "Lo más buscado en Chile esta semana, y si conviene comprarlo"
    desc = "Las búsquedas que más crecen en Chile esta semana, según Google y Mercado Libre, con nuestro veredicto: si hoy está a buen precio o conviene esperar."
    html = f"""<!doctype html>
<html lang="es-CL">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)} · La Pillé</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITIO}/tendencias.html">
<meta property="og:type" content="website"><meta property="og:site_name" content="La Pillé">
<meta property="og:title" content="{e(titulo)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{SITIO}/tendencias.html"><meta property="og:image" content="{SITIO}/compartir.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="apple-touch-icon" href="{SITIO}/icono-180.png">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700;12..96,800&family=Inter:wght@400;500;600;700&display=swap">
<link rel="stylesheet" href="{SITIO}/estilos.css">
<style>.trends{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}}.trend{{border:1px solid var(--line);border-radius:14px;padding:14px;display:flex;flex-direction:column;gap:10px;background:#fff}}.trend-head{{display:flex;flex-direction:column;gap:2px}}.trend .muted{{font-size:13px}}.v-none{{background:#F3F4F6;color:var(--ink-2)}}</style>
{script_gc}
</head>
<body>
<header class="top"><div class="wrap top-row"><a href="{SITIO}/" class="brand"><span class="brand-name">La Pillé</span><span class="brand-tag">Descuentos reales, sin inflar</span></a><a href="https://t.me/lapillecl" class="btn btn-ink btn-canal" style="margin-left:auto" target="_blank" rel="noopener"><span>Únete al canal</span></a></div></header>
<main><section class="wrap block">
<nav class="muted" aria-label="Ruta"><a href="{SITIO}/">Inicio</a> › Tendencias</nav>
<h1 class="h2 h2-lg">Lo más buscado en Chile esta semana</h1>
<p style="max-width:70ch;color:var(--ink-2);font-size:17px;margin:0">Google y Mercado Libre te dicen qué se está buscando. Nosotros te decimos si conviene comprarlo hoy. Al lado de cada búsqueda va nuestro veredicto, según el historial de precios de 90 días.</p>
<p class="muted" style="margin:0">Actualizado el {fecha}. Mostramos lo más <strong>buscado</strong>, no lo más vendido. Fuentes: Google Trends (Chile, comparado con un mes normal de los últimos 5 años) y tendencias de búsqueda de Mercado Libre.</p>
<div class="trends">
{filas}
</div>
<p style="margin-top:8px"><a class="btn btn-accent" href="{SITIO}/">Ver todas las ofertas</a> <a class="btn btn-line" href="{SITIO}/guias.html">Guías de regalo</a></p>
</section></main>
<footer class="foot"><div class="wrap foot-row"><div><span class="brand-name brand-sm">La Pillé</span><p>La Pillé es un sitio independiente y no representa a ninguna tienda.</p></div><nav class="foot-nav" aria-label="Pie de página"><a href="{SITIO}/tendencias.html">Tendencias</a><a href="{SITIO}/guias.html">Guías</a><a href="{SITIO}/como-saber-si-un-descuento-es-real.html">¿Descuento real?</a><a href="{SITIO}/como-verificamos.html">Cómo verificamos</a><a href="{SITIO}/terminos.html">Términos</a></nav></div></footer>
</body></html>
"""
    open("tendencias.html", "w", encoding="utf-8").write(html)
    con = sum(1 for t in datos["terminos"] if mejor(ofertas, t.get("palabras", [t["termino"]])))
    print(f"Tendencias: {len(datos['terminos'])} búsquedas, {con} con oferta revisada.")


if __name__ == "__main__":
    main()
