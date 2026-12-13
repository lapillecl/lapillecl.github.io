"""Informe semanal de la web desde GoatCounter -> herramientas/medicion-semanal.json

Lo lee la tarea diaria los lunes para ajustar el mapa de demanda.
Variables: GOATCOUNTER_TOKEN (secreto, permiso "Read statistics"), GOATCOUNTER_SITIO (ej. lapille).
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

TOKEN = os.environ.get("GOATCOUNTER_TOKEN", "")
SITIO = os.environ.get("GOATCOUNTER_SITIO", "lapille")
BASE = f"https://{SITIO}.goatcounter.com/api/v0"
SALIDA = "herramientas/medicion-semanal.json"


def get(ruta, **params):
    url = f"{BASE}{ruta}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def main():
    if not TOKEN:
        sys.exit("Falta el secreto GOATCOUNTER_TOKEN.")
    fin = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    ini = fin - timedelta(days=7)
    rango = {"start": ini.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": fin.strftime("%Y-%m-%dT%H:%M:%SZ")}

    try:
        yo = get("/me")
        print("Conectado a GoatCounter como:", (yo.get("user") or {}).get("email", "?"))
    except urllib.error.HTTPError as e:
        # /me a veces responde 404 aunque la clave sirva: solo es fatal si la clave no tiene permiso (401/403)
        if e.code in (401, 403):
            sys.exit(f"La clave no funciona (GoatCounter respondió {e.code}): {e.read().decode()[:200]}")
        print(f"Aviso: /me respondió {e.code}; sigo con las estadísticas.")

    rutas = []
    params = dict(rango, limit=100)
    for _ in range(10):  # paginar
        try:
            r = get("/stats/hits", **params)
        except urllib.error.HTTPError as e:
            cuerpo = e.read().decode()[:200]
            if e.code == 404:  # sin datos todavía en el rango
                print("Sin páginas registradas en el rango:", cuerpo)
                break
            sys.exit(f"GoatCounter respondió {e.code}: {cuerpo}")
        for h in r.get("hits", []):
            rutas.append({"ruta": h.get("path", ""), "titulo": h.get("title", ""), "evento": bool(h.get("event")), "conteo": int(h.get("count") or 0)})
        if not r.get("more") or not r.get("hits"):
            break
        params["exclude_paths"] = ",".join(str(h.get("path_id")) for h in r["hits"] if h.get("path_id") is not None)

    total = {}
    try:
        total = get("/stats/total", **rango)
    except Exception as e:
        print("total no disponible:", e)
    refs = []
    try:
        refs = [{"origen": x.get("name") or "(directo)", "conteo": int(x.get("count") or 0)} for x in get("/stats/toprefs", **dict(rango, limit=10)).get("stats", [])]
    except Exception as e:
        print("referencias no disponibles:", e)

    def grupo(prefijo):
        return sorted([x for x in rutas if x["ruta"].startswith(prefijo)], key=lambda x: -x["conteo"])

    clics = grupo("clic/")
    por_cat, por_ver = {}, {}
    for c in clics:
        partes = c["ruta"].split("/")
        if len(partes) >= 4:
            por_cat[partes[1]] = por_cat.get(partes[1], 0) + c["conteo"]
            por_ver[partes[2]] = por_ver.get(partes[2], 0) + c["conteo"]

    informe = {
        "desde": rango["start"], "hasta": rango["end"],
        "visitas": total.get("total") if isinstance(total, dict) else None,
        "paginas": sorted([x for x in rutas if not x["evento"]], key=lambda x: -x["conteo"])[:15],
        "clicsTotal": sum(c["conteo"] for c in clics),
        "clicsPorCategoria": dict(sorted(por_cat.items(), key=lambda x: -x[1])),
        "clicsPorVeredicto": por_ver,
        "ofertasConMasClics": [{"oferta": c["ruta"].split("/")[-1], "nombre": c["titulo"], "clics": c["conteo"]} for c in clics[:15]],
        "busquedas": [{"termino": b["titulo"] or b["ruta"].split("/", 1)[-1], "veces": b["conteo"]} for b in grupo("busqueda/")[:30]],
        "busquedasSinResultado": [{"termino": b["titulo"] or b["ruta"].split("/", 1)[-1], "veces": b["conteo"]} for b in grupo("busqueda-sin-resultado/")[:30]],
        "origenes": refs,
    }
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(informe, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"Visitas: {informe['visitas']} · clics: {informe['clicsTotal']} · búsquedas sin resultado: {len(informe['busquedasSinResultado'])}")


if __name__ == "__main__":
    main()
