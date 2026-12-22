"""Escribe las ofertas vigentes directamente en el HTML de la portada (entre <!--OFERTAS-INICIO--> y <!--OFERTAS-FIN-->).

Así Google (y cualquiera sin JavaScript) ve las ofertas aunque la página las vuelva a dibujar con app.js.
Corre en el flujo "Mantención del sitio" después de cada cambio de ofertas.json y a diario.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from guias import tarjeta, orden, vigente, ver  # noqa: E402

ofertas = [o for o in json.load(open("ofertas.json", encoding="utf-8")) if vigente(o) and o.get("id") and o.get("link") and ver(o) != "espera"]
# Solo las 48 primeras en el HTML: con todas, la portada pesaba ~250 KB y se ponía lenta (las demás están en guías y categorías).
bloque = "\n".join(tarjeta(o, "portada") for o in orden(ofertas)[:48])
html = open("index.html", encoding="utf-8").read()
nuevo = re.sub(r"<!--OFERTAS-INICIO-->.*?<!--OFERTAS-FIN-->", lambda m: "<!--OFERTAS-INICIO-->\n" + bloque + "\n<!--OFERTAS-FIN-->", html, flags=re.S)
if nuevo != html:
    open("index.html", "w", encoding="utf-8").write(nuevo)
print(f"Portada: {len(ofertas)} ofertas escritas en el HTML.")
