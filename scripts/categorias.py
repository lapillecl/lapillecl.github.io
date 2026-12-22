"""Ordena el catálogo: categoría según el producto (no según la búsqueda), colecciones por intención
y saca lo que no aporta valor (repuestos, piezas, juegos de hace años).

  python scripts/categorias.py          -> normaliza ofertas.json en el lugar
  python scripts/categorias.py --ver    -> muestra qué cambiaría, sin escribir

Lo corre la Mantención del sitio en cada cambio de ofertas.json. Decidido con Lucas el 13 dic 2026.
"""
import json, os, re, sys, unicodedata

CATEGORIAS = ["Moda y accesorios", "Calzado", "Deporte y aire libre", "Belleza y perfumes",
              "Hogar y cocina", "Tecnología y gamer", "Niños y juguetes"]

# Categorías antiguas -> nuevas (si ninguna regla calza con el nombre).
ANTES = {"Zapatillas y deporte": "Deporte y aire libre", "Juguetes y niños": "Niños y juguetes",
         "Electrohogar": "Hogar y cocina", "Tecnología": "Tecnología y gamer", "Gamer": "Tecnología y gamer",
         "Belleza": "Belleza y perfumes"}

# Reglas en orden: la primera que calza gana. Se comparan sin tildes y en minúsculas.
REGLAS = [
    ("Calzado", r"\b(zapatillas?|zapatos?|botin(es)?|botas?|sandalias?|chalas?|pantuflas?|mocasin(es)?|alpargatas?|crocs|hawaianas)\b"),
    ("Niños y juguetes", r"\b(lego|juguetes?|munec[ao]s?|peluches?|barbie|hot ?wheels|play ?doh|nerf|juegos? de mesa|rompecabezas|puzzle|"
                         r"infantil(es)?|ninos?|ninas?|kids|bebes?|baby|didactic[oa]s?|dora|paw patrol|pista de autos|control remoto|"
                         r"scooter|monopatin|equilibrio|balance|triciclo|disfraz|bingo|taboo|adivina|pokemon|gabby|gaby|moana|hello kitty|playgro|fisher)\b"),
    ("Tecnología y gamer", r"\b(smartwatch|reloj inteligente|audifonos?|parlantes?|bluetooth|notebook|tablet|monitor|teclado|mouse|celular|"
                           r"smart ?tv|televisor|consola|nintendo|switch|ps5|ps4|playstation|xbox|gamer|kindle|camara|router|impresora|"
                           r"cargador|power ?bank|drone?|chromecast|juego .*(ps5|ps4|switch|xbox))\b"),
    ("Belleza y perfumes", r"\b(perfumes?|edp|edt|colonia|cremas?|serum|maquillaje|labial|mascara de pestanas|alisador|secador|rizador|"
                           r"plancha de pelo|afeitadora|depiladora|cepillo electrico|skincare|shampoo|protector solar|bloqueador|set de regalo|set regalo)\b"),
    ("Deporte y aire libre", r"\b(bicicletas?|mancuernas?|pesa rusa|kettlebell|yoga|colchoneta|cooler|carpa|saco de dormir|camping|trekking|"
                             r"botella (termica|deportiva)|patines|skate|pelota|balon|raqueta|padel|piscinas?|inflable|quitasol|silla de playa|"
                             r"bodyboard|cana de pescar|casco|guantes de box|calzas deportivas|short deportivo|polera deportiva|camiseta de futbol)\b"),
    ("Hogar y cocina", r"\b(cafetera|freidora|licuadora|batidora|microondas|horno|aspiradora|ventilador|hervidor|sarten|ollas?|cuchillos?|"
                       r"vasos?|tazas?|termo|sabanas?|plumon|almohadas?|toallas?|cortinas?|lamparas?|organizador|decoracion|decorativ[oa]|navidad|"
                       r"navideno|arbol|parrilla|asado|plancha a vapor|purificador|aire acondicionado|pesa digital|balanza|escalera|repisa|vajilla|"
                       r"escritorio|silla de escritorio|silla ergonomica|velador|rack|mesa de centro|mesa plegable|estante|estanteria|zapatero|comoda|"
                       r"closet|sillon|puff|espejo|mueble|futon)\b"),
    ("Moda y accesorios", r"\b(poleras?|poleron(es)?|camisas?|blusas?|vestidos?|jeans|pantalon(es)?|short|falda|chaquetas?|parka|"
                          r"traje de bano|bikini|pijama|calcetin(es)?|ropa interior|boxer|mochilas?|cartera|bolsos?|billetera|lentes de sol|"
                          r"relojes?|gorros?|jockey|sombrero|cinturon|bufanda|joyas?|aros|collar|pulsera)\b"),
]

# Lo que no se publica: repuestos y piezas, consumibles sin valor de regalo, juegos con muchos años.
EXCLUIR = r"\b(repuestos?|rodamientos?|bateria (para |de )?(notebook|laptop)|cartuchos?|toner|recambios?|adaptador|cable|funda|carcasa|mica|toallas humedas|panales)\b"
JUEGO_VIEJO = r"\b(?:nba 2k|2k|fifa|fc|madden|pes)\s?(\d{2})\b"

# Colecciones por intención = segmentos «¿Para quién es?» (herramientas/segmentos.json, 21 dic 2026).
# Se suman a las que ya traiga la oferta. Las de temporada solo se asignan dentro de sus fechas (hora de Chile).
def _cargar_segmentos(ruta=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "herramientas", "segmentos.json")):
    try:
        return json.load(open(ruta, encoding="utf-8")).get("segmentos", [])
    except (OSError, ValueError):
        return []


def en_temporada(seg, hoy=None):
    t = seg.get("temporada")
    if not t:
        return True
    from datetime import datetime, timedelta, timezone
    md = (hoy or (datetime.now(timezone.utc) - timedelta(hours=3))).strftime("%m-%d")
    d, h = t.get("desde", "01-01"), t.get("hasta", "12-31")
    return d <= md <= h if d <= h else (md >= d or md <= h)


def _regla(r, seg_excluye):
    def f(n, c):
        if r.get("categorias") and c not in r["categorias"]:
            return False
        if r.get("incluye") and not re.search(r["incluye"], n):
            return False
        if r.get("excluye") and re.search(r["excluye"], n):
            return False
        return not (seg_excluye and re.search(seg_excluye, n))
    return f


SEGMENTOS = _cargar_segmentos()
COLECCIONES = [(s["nombre"], (lambda fs: lambda n, c: any(f(n, c) for f in fs))([_regla(r, s.get("excluye")) for r in s.get("reglas", [])]))
               for s in SEGMENTOS if en_temporada(s)]
# Todas (también fuera de temporada): se limpian de las ofertas para que no queden pegadas.
TODAS_COLECCIONES = {s["nombre"] for s in SEGMENTOS}


def plano(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def categoria(nombre, actual=""):
    n = plano(nombre)
    for cat, rx in REGLAS:
        if re.search(rx, n):
            return cat
    return ANTES.get(actual, actual if actual in CATEGORIAS else "Hogar y cocina")


def sin_valor(nombre, anio_actual=26):
    n = plano(nombre)
    if re.search(EXCLUIR, n):
        return True
    m = re.search(JUEGO_VIEJO, n)
    return bool(m and int(m.group(1)) < anio_actual - 1)


def normalizar(ofertas):
    """Devuelve (ofertas_ordenadas, cambios)."""
    out, cambios = [], []
    for o in ofertas:
        if sin_valor(o.get("nombre", "")):
            cambios.append(f"fuera (sin valor): {o.get('nombre', '')[:60]}")
            continue
        n = plano(o.get("nombre", ""))
        nueva = categoria(o.get("nombre", ""), o.get("categoria", ""))
        if nueva != o.get("categoria"):
            cambios.append(f"{o.get('categoria')} -> {nueva}: {o.get('nombre', '')[:50]}")
            o["categoria"] = nueva
        cols = [c for c in o.get("colecciones", []) if c not in TODAS_COLECCIONES]
        cols += [x for x, f in COLECCIONES if f(n, nueva)]
        if cols != o.get("colecciones", []):
            if cols:
                o["colecciones"] = cols
            else:
                o.pop("colecciones", None)
        out.append(o)
    return out, cambios


def codigo(i):
    """Mismo código corto que usa lista.js (djb2 en base 36, 6 caracteres)."""
    h = 5381
    for ch in i:
        h = ((h * 33) ^ ord(ch)) & 0xFFFFFFFF
    n, s = h, ""
    while n:
        n, r = divmod(n, 36)
        s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
    return ("000000" + (s or "0"))[-6:]


def registrar_vistas(ofertas, ruta="ofertas-vistas.json", dias=60):
    """Guarda nombre y foto de cada oferta publicada (60 días) para las listas de deseos compartidas."""
    from datetime import datetime, timedelta, timezone
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        vistas = json.load(open(ruta, encoding="utf-8"))
    except Exception:
        vistas = {}
    for o in ofertas:
        vistas[codigo(str(o.get("id", "")))] = {"id": o.get("id"), "n": o.get("nombre", "")[:90], "f": o.get("foto", ""), "v": hoy}
    corte = (datetime.now(timezone.utc) - timedelta(days=dias)).strftime("%Y-%m-%d")
    vistas = {k: v for k, v in vistas.items() if v.get("v", hoy) >= corte}
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(vistas, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    ofertas = json.load(open("ofertas.json", encoding="utf-8"))
    nuevas, cambios = normalizar(ofertas)
    if "--ver" not in sys.argv:
        registrar_vistas(nuevas)
    print("\n".join(cambios) or "Sin cambios de categoría.")
    if "--ver" not in sys.argv:
        with open("ofertas.json", "w", encoding="utf-8") as f:
            f.write(json.dumps(nuevas, ensure_ascii=False, indent=1) + "\n")
