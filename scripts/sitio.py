"""Mantención automática del sitio de La Pillé.

  python scripts/sitio.py vigilar   -> revisa links de afiliado y fotos de las ofertas vigentes.
                                       Saca de ofertas.json las que tienen el link caído (404/410 o publicación
                                       finalizada/pausada) y escribe herramientas/vigilante.json con el detalle.
  python scripts/sitio.py paginas   -> genera o/<id>.html (vista previa al compartir: foto, precio, veredicto),
                                       sitemap.xml y robots.txt.
Variables: SITIO (por defecto https://lapille.cl).
"""
import html, json, os, re, shutil, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

SITIO = os.environ.get("SITIO", "https://lapille.cl").rstrip("/")
AHORA = datetime.now(timezone.utc)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
SENALES_CAIDA = [
    "publicación finalizada", "publicacion finalizada", "publicación pausada", "publicacion pausada",
    "esta publicación ya no está disponible", "producto no disponible", "este producto no está disponible",
    "sin stock", "no hay stock", "producto agotado", "agotado temporalmente",
]
VEREDICTO = {"compra": "🔥 Pillé · Compra", "buen-precio": "👍 Buen precio", "espera": "⏳ Mejor esperar"}


def leer(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def escribir_json(ruta, datos):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
        f.write("\n")


def vigente(o):
    try:
        return datetime.fromisoformat(str(o.get("vence")).replace("Z", "+00:00")) > AHORA
    except ValueError:
        return True


def pesos(n):
    return "$" + f"{int(round(float(n))):,}".replace(",", ".")


def abrir(url, leer_cuerpo=False):
    """Devuelve (código, url_final, texto) sin lanzar excepción."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es-CL,es;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            cuerpo = r.read(400_000).decode("utf-8", "ignore").lower() if leer_cuerpo else ""
            return r.status, r.geturl(), cuerpo
    except urllib.error.HTTPError as e:
        return e.code, url, ""
    except Exception as e:  # red, DNS, timeout
        return 0, url, str(e)


def vigilar():
    ofertas = leer("ofertas.json", [])
    problemas, caidas, ok, no_verif = [], [], 0, 0
    for o in ofertas:
        if not vigente(o):
            continue
        link = o.get("link", "")
        if any(t in link for t in ("falabella", "meli.la", "mercadolibre", "mercadolivre")):
            # Falabella y Mercado Libre no se pueden revisar bien desde los servidores de GitHub (bloqueos, páginas de
            # verificación, textos de otras variantes). El robot de Lucas revisa el stock cada noche con un navegador real,
            # así que aquí NO se retira nada de esas tiendas: solo se revisa la foto. (15 dic 2026: retiraba todas las de Meli.)
            no_verif += 1
            if o.get("foto"):
                fc, _, _ = abrir(o["foto"])
                if fc not in (200, 0):
                    problemas.append({"id": o["id"], "nombre": o.get("nombre", ""), "link": "no-verificable", "foto": f"rota ({fc})"})
            continue
        cod, final, cuerpo = abrir(link, leer_cuerpo=True)
        estado = "ok"
        if cod in (404, 410):
            estado = "caida"
        elif cod == 200 and any(s in cuerpo for s in SENALES_CAIDA):
            estado = "caida"
        elif cod in (403, 429) and "falabella" in o.get("link", ""):
            estado = "no-verificable"  # Falabella bloquea las revisiones automáticas; la pasada diaria lo revisa en el navegador
        elif cod != 200:
            estado = f"revisar (respuesta {cod or 'sin conexión'})"  # 403/429 suelen ser bloqueos a robots, no caídas
        foto_estado = "ok"
        if o.get("foto"):
            fc, _, _ = abrir(o["foto"])
            if fc not in (200, 0):  # 0 = sin conexión, no lo contamos como foto rota
                foto_estado = f"rota ({fc})"
        if estado == "caida":
            caidas.append(o["id"])
        if estado == "no-verificable":
            no_verif += 1
            if foto_estado == "ok":
                continue
        if estado not in ("ok", "no-verificable") or foto_estado != "ok":
            problemas.append({"id": o["id"], "nombre": o.get("nombre", ""), "link": estado, "foto": foto_estado})
        else:
            ok += 1

    if caidas:
        escribir_json("ofertas.json", [o for o in ofertas if o.get("id") not in caidas])

    # Historial propio de precios (una línea por oferta vigente y día), para informes futuros
    os.makedirs("herramientas/historial", exist_ok=True)
    ruta_h = f"herramientas/historial/ofertas-{AHORA.strftime('%Y-%m')}.jsonl"
    hoy = AHORA.strftime("%Y-%m-%d")
    ya = set()
    if os.path.exists(ruta_h):
        for linea in open(ruta_h, encoding="utf-8"):
            try:
                r = json.loads(linea); ya.add((r.get("fecha"), r.get("id")))
            except ValueError:
                pass
    with open(ruta_h, "a", encoding="utf-8") as f:
        for o in ofertas:
            if vigente(o) and o.get("id") not in caidas and (hoy, o.get("id")) not in ya:
                f.write(json.dumps({"fecha": hoy, "id": o["id"], "nombre": o.get("nombre"), "tienda": "falabella" if "falabella" in o.get("link", "") else "mercadolibre",
                                    "precio": o.get("precio"), "habitual": o.get("habitual"), "minimo": o.get("minimo"), "veredicto": o.get("veredicto") or "compra"}, ensure_ascii=False) + "\n")

    # ¿Corrió la pasada diaria? Se mira la oferta verificada más reciente.
    fechas = []
    for o in ofertas:
        try:
            fechas.append(datetime.fromisoformat(str(o.get("verificado")).replace("Z", "+00:00")))
        except ValueError:
            pass
    ultima = max(fechas) if fechas else None
    sin_pasada = ultima is None or AHORA - ultima > timedelta(hours=30)
    vigentes = sum(1 for o in ofertas if vigente(o) and o.get("id") not in caidas)

    informe = {
        "revisado": AHORA.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "vigentes": vigentes,
        "linksOk": ok,
        "noVerificablesDesdeGitHub": no_verif,
        "retiradasPorLinkCaido": caidas,
        "problemas": problemas,
        "ultimaVerificacion": ultima.strftime("%Y-%m-%dT%H:%M:%SZ") if ultima else None,
        "pasadaDiariaAtrasada": sin_pasada,
    }
    escribir_json("herramientas/vigilante.json", informe)
    print(f"Vigentes: {vigentes} · ok: {ok} · retiradas: {len(caidas)} · con problemas: {len(problemas)} · pasada atrasada: {sin_pasada}")

    # Resumen para el aviso (lo usa el flujo de GitHub para abrir un aviso si hace falta)
    lineas = []
    if sin_pasada:
        lineas.append(f"- La pasada diaria no ha verificado ofertas desde {informe['ultimaVerificacion']} (más de 30 horas). ¿Estaba el PC apagado?")
    if caidas:
        lineas.append(f"- Se retiraron {len(caidas)} ofertas con el link caído: {', '.join(caidas)}.")
    rotas = [p for p in problemas if p["foto"] != "ok"]
    if rotas:
        lineas.append(f"- {len(rotas)} ofertas con la foto rota (la web muestra el nombre de la categoría): {', '.join(p['id'] for p in rotas)}.")
    if vigentes < 200:
        lineas.append(f"- Quedan solo {vigentes} ofertas vigentes (piso: 200, meta: 300).")
    with open("herramientas/vigilante-aviso.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + ("\n" if lineas else ""))


def pagina_oferta(o):
    nombre = o.get("nombre", "Oferta")
    precio = pesos(o.get("precio", 0))
    ahorro = float(o.get("habitual", 0)) - float(o.get("precio", 0))
    ver = VEREDICTO.get(o.get("veredicto") or "compra", "")
    titulo = f"{nombre} a {precio}"
    desc = f"{ver}. " + (f"Ahorras {pesos(ahorro)} vs. su precio habitual. " if ahorro > 0 else "") + (o.get("porque") or "")
    destino = f"{SITIO}/#o-{o['id']}"
    foto = o.get("foto") or SITIO + "/compartir-v2.png"
    if "mlstatic.com" in foto and foto.endswith(".webp"):
        foto = foto[:-5] + ".jpg"  # WhatsApp no siempre muestra webp en la vista previa
    e = lambda s: html.escape(str(s), quote=True)
    return f"""<!doctype html>
<html lang="es-CL"><head><meta charset="utf-8">
<title>{e(titulo)} · La Pillé</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{e(desc)}">
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{e(SITIO)}/">
<meta property="og:type" content="product">
<meta property="og:site_name" content="La Pillé">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{e(foto)}">
<meta property="og:url" content="{e(SITIO)}/o/{e(o['id'])}.html">
<meta name="twitter:card" content="summary">
<meta http-equiv="refresh" content="0; url={e(destino)}">
<script>location.replace({json.dumps(destino)});</script>
</head><body><p><a href="{e(destino)}">Ver la oferta en La Pillé</a></p></body></html>
"""


def paginas():
    ofertas = [o for o in leer("ofertas.json", []) if vigente(o) and o.get("id")]
    if os.path.isdir("o"):
        shutil.rmtree("o")
    os.makedirs("o")
    for o in ofertas:
        oid = re.sub(r"[^\w-]", "", str(o["id"]))
        if oid:
            o = dict(o, id=oid)
            with open(f"o/{oid}.html", "w", encoding="utf-8") as f:
                f.write(pagina_oferta(o))
    hoy = AHORA.strftime("%Y-%m-%d")
    urls = [(f"{SITIO}/", "daily", "1.0"), (f"{SITIO}/tendencias.html", "weekly", "0.8"), (f"{SITIO}/como-saber-si-un-descuento-es-real.html", "monthly", "0.8"), (f"{SITIO}/calendario-de-ofertas.html", "monthly", "0.8"), (f"{SITIO}/cyberday.html", "weekly", "0.8"), (f"{SITIO}/como-verificamos.html", "monthly", "0.5"), (f"{SITIO}/terminos.html", "yearly", "0.2")]
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for loc, freq, prio in urls:
            f.write(f"  <url><loc>{loc}</loc><lastmod>{hoy}</lastmod><changefreq>{freq}</changefreq><priority>{prio}</priority></url>\n")
        f.write("</urlset>\n")
    with open("robots.txt", "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nDisallow: /herramientas/\nDisallow: /scripts/\n\nSitemap: {SITIO}/sitemap.xml\n")
    print(f"Páginas para compartir: {len(ofertas)}; sitemap y robots listos.")


if __name__ == "__main__":
    {"vigilar": vigilar, "paginas": paginas}.get(sys.argv[1] if len(sys.argv) > 1 else "paginas", paginas)()
