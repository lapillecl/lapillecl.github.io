"""Ordena el catálogo: categoría según el producto (no según la búsqueda), colecciones por intención
y saca lo que no aporta valor (repuestos, piezas, juegos de hace años).

  python scripts/categorias.py          -> normaliza ofertas.json en el lugar
  python scripts/categorias.py --ver    -> muestra qué cambiaría, sin escribir

Lo corre la Mantención del sitio en cada cambio de ofertas.json. Decidido con Lucas el 13 dic 2026.
"""
import json, re, sys, unicodedata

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

# Colecciones por intención (se suman a las que ya traiga la oferta).
COLECCIONES = [
    ("Regalos para niños", lambda n, c: c == "Niños y juguetes"),
    ("Regalos para ella", lambda n, c: re.search(r"\b(mujer|dama|femenin[oa]|ella)\b", n) and not re.search(r"\bhombre\b", n)
        or (c == "Belleza y perfumes" and re.search(r"\b(alisador|secador|rizador|depiladora|maquillaje|labial)\b", n))),
    ("Regalos para él", lambda n, c: re.search(r"\b(hombre|varon|masculin[oa])\b", n) and not re.search(r"\bmujer\b", n)
        or re.search(r"\b(afeitadora|barba)\b", n)),
    ("Para el calor", lambda n, c: re.search(r"\b(piscinas?|cooler|ventilador|quitasol|traje de bano|bikini|protector solar|bloqueador|"
                                            r"sandalias?|chalas?|lentes de sol|inflable|playa|aire acondicionado|climatizador|botella)\b", n)),
]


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
        cols = [c for c in o.get("colecciones", []) if c not in {x for x, _ in COLECCIONES}]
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
