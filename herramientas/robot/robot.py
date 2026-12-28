# -*- coding: utf-8 -*-
"""Robot de La Pillé · parte 1: revisión diaria de stock y precio (sin Claude, sin tokens).

Corre en el computador de Lucas (Programador de tareas de Windows). Solo usa la librería estándar de Python.

Qué hace:
  1. Baja ofertas.json desde GitHub.
  2. Revisa cada oferta (vigente o vencida hace menos de 10 días) directo en la tienda, con la URL limpia:
     - Falabella: /falabella-cl/search?Ntt=<SKU> -> datos del producto (stock, tallas, precio).
     - Mercado Libre: página del producto (precio, publicación pausada, botón de compra).
  3. Reglas (las mismas de la pasada diaria):
     - sin stock / ya no existe / pausada / menos de 30% de tallas -> sale.
     - precio más alto que el publicado -> sale.
     - precio más bajo -> se actualiza el precio y el "porque".
     - igual y con stock -> se extiende "vence" (Pillé 48 h; Buen precio y Espérate 7 días).
     - vencida hace más de 10 días -> sale.
  4. Freno de seguridad: si más del 30% de las consultas fallan, o la revisión fuera a sacar más de la mitad,
     no sube nada y avisa.
  5. Sube ofertas.json a GitHub (eso dispara Telegram, portada, guías, etc.) y manda un resumen a Telegram.

Uso:
  py robot.py --configurar pide los tokens (los pegas cuando los pida) y los guarda en robot.env
  py robot.py --configurar-buffer  guarda la clave de Buffer (publica carruseles y videos solo)
  py robot.py --carrusel semana --borrador  arma un carrusel y lo deja como borrador en Buffer (prueba)
  py robot.py --prueba     revisa y muestra el resultado, sin subir nada
  py robot.py              revisa, sube y avisa
  py robot.py --sin-buscar solo revisa lo vigente (parte 1), sin buscar nuevas
  py robot.py --login-creators abre Edge para iniciar sesión en Creators F (una vez)
  py robot.py --login-meli     abre Edge para iniciar sesión en Mercado Libre (una vez)
  py robot.py --forzar     igual, pero sin el freno de "sacar más de la mitad" (solo si Claude lo revisó)

Configuración: archivo robot.env en la misma carpeta (nunca se sube a GitHub):
  GITHUB_TOKEN=...          token "fine-grained" con permiso Contents: Read and write SOLO en lapillecl/lapillecl.github.io
  TELEGRAM_BOT_TOKEN=...    token del bot de La Pillé (el mismo del secreto de GitHub)
  BUFFER_TOKEN=...          opcional: clave de Buffer (publish.buffer.com/settings/api) para publicar en IG, TikTok y YouTube
  TELEGRAM_CHAT_ID=...      opcional: si falta, el robot lo busca solo (escríbele /start al bot antes)
"""
import base64, json, os, random, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


class _Doble:
    """Escribe la salida en pantalla, en robot-ultimo.log y en robot.log, al instante (para ver el avance en vivo)."""
    def __init__(self, *salidas):
        self.salidas = [x for x in salidas if x]
    def write(self, t):
        for x in self.salidas:
            try:
                x.write(t); x.flush()
            except Exception:
                pass
    def flush(self):
        for x in self.salidas:
            try:
                x.flush()
            except Exception:
                pass


try:
    _dir = os.path.dirname(os.path.abspath(__file__))
    _hist = open(os.path.join(_dir, "robot.log"), "a", encoding="utf-8") if sys.stdout.isatty() or True else None
    sys.stdout = _Doble(sys.stdout, open(os.path.join(_dir, "robot-ultimo.log"), "w", encoding="utf-8"), _hist)
    sys.stderr = sys.stdout
except Exception:
    pass

REPO = "lapillecl/lapillecl.github.io"
ARCHIVO = "ofertas.json"
CARPETA = os.path.dirname(os.path.abspath(__file__))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
PAUSA = 1.5            # segundos entre consultas a una tienda
MAX_VENCIDA_DIAS = 10
MIN_TALLAS = 0.30
FMT = "%Y-%m-%dT%H:%M:%SZ"
AHORA = datetime.now(timezone.utc)


# ---------- utilidades ----------
def leer_env():
    cfg = {}
    ruta = os.path.join(CARPETA, "robot.env")
    if os.path.exists(ruta):
        for linea in open(ruta, encoding="utf-8"):
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("GITHUB_TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        cfg.setdefault(k, os.environ.get(k, ""))
    return cfg


def configurar():
    import getpass
    ruta = os.path.join(CARPETA, "robot.env")
    actual = leer_env()
    print("Configuración del robot de La Pillé. Pega cada token y presiona Enter.")
    print("(No se ve lo que pegas: es normal. Enter vacío = dejar el que ya está.)\n")
    nuevos = {}
    for clave, ayuda in (("GITHUB_TOKEN", "Token de GitHub (empieza con github_pat_)"),
                         ("TELEGRAM_BOT_TOKEN", "Token del bot de Telegram (de @BotFather)")):
        v = getpass.getpass(f"{ayuda}: ").strip()
        valido = (v.startswith(("github_pat_", "ghp_")) if clave == "GITHUB_TOKEN"
                  else bool(re.fullmatch(r"\d{6,}:[\w-]{30,}", v)))
        if v and not valido:
            print(f"  ⚠ Eso no parece un {ayuda.split(' (')[0].lower()}: lo ignoro y dejo el anterior.")
            v = ""
        nuevos[clave] = v or actual.get(clave, "")
    for k, v in actual.items():  # conservar el resto de la configuración
        if k not in nuevos and v:
            nuevos[k] = v
    with open(ruta, "w", encoding="utf-8") as f:
        for k, v in nuevos.items():
            if v:
                f.write(f"{k}={v}\n")
    print("\nGuardado en robot.env. Probando...")
    cfg = leer_env()
    try:
        gh_bajar(cfg.get("GITHUB_TOKEN", ""), exigir=True)
        print("  GitHub: OK")
    except SystemExit as e:
        print("  GitHub: FALLA ->", e)
    print("  Telegram:", "OK (chat encontrado)" if tg_chat(cfg) else "falta escribirle /start al bot o revisar el token")


def pedir(url, cabeceras=None, datos=None, metodo=None, tiempo=25):
    h = {"User-Agent": UA, "Accept-Language": "es-CL,es;q=0.9"}
    h.update(cabeceras or {})
    req = urllib.request.Request(url, data=datos, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=tiempo) as r:
            return r.status, r.geturl(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, e.read().decode("utf-8", "replace")
    except Exception as e:  # red caída, tiempo agotado, etc.
        return 0, url, str(e)


def pesos(n):
    return "$" + f"{int(n):,}".replace(",", ".")


def num(s):
    d = re.sub(r"[^\d]", "", str(s or ""))
    return int(d) if d else None


# ---------- navegador real (Edge vía Playwright) ----------
# Falabella bloquea (403) las consultas que no vienen de un navegador. Si Playwright está instalado,
# el robot abre Microsoft Edge (viene con Windows) en segundo plano y consulta desde la página de la tienda,
# igual que una persona. Sin Playwright usa consultas simples (pueden ser bloqueadas).
class Navegador:
    def __init__(self):
        self.ctx = None
        self.paginas = {}
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            print("Aviso: Playwright no está instalado; uso consultas simples (Falabella puede bloquearlas).")
            print("        Instálalo con 0-instalar.bat\n")
            return
        # Visible por defecto: Falabella bloquea (403) el navegador invisible. ROBOT_VISIBLE=0 lo oculta.
        visible = (os.environ.get("ROBOT_VISIBLE") or leer_env().get("ROBOT_VISIBLE") or "1") != "0"
        self.pw = sync_playwright().start()
        for canal in ("msedge", "chrome", None):
            try:
                self.ctx = self.pw.chromium.launch_persistent_context(
                    os.path.join(CARPETA, "perfil-navegador"), channel=canal, headless=not visible,
                    args=["--disable-blink-features=AutomationControlled"], locale="es-CL",
                    viewport={"width": 1280, "height": 900})
                print(f"Navegador: {canal or 'chromium de Playwright'}{' (visible)' if visible else ''}\n")
                break
            except Exception:
                continue
        if not self.ctx:
            print("Aviso: no pude abrir un navegador; uso consultas simples.\n")
            return
        self.reponer_sesiones()

    SESIONES = os.path.join(CARPETA, "sesiones.json")
    DOMINIOS_SESION = ("creators.falabella.com", "mercadolibre.cl", "mercadolibre.com")

    def reponer_sesiones(self):
        """Repone las cookies de sesión de Creators F y Meli que el navegador pierde al cerrarse (solo las que faltan)."""
        try:
            guardadas = json.load(open(self.SESIONES, encoding="utf-8"))
        except Exception:
            return
        actuales = {(c["domain"], c["name"], c["path"]) for c in self.ctx.cookies()}
        faltan = [c for c in guardadas if (c["domain"], c["name"], c["path"]) not in actuales
                  and (c.get("expires", -1) in (-1, None) or c["expires"] > time.time())]
        if faltan:
            try:
                self.ctx.add_cookies(faltan)
            except Exception as e:
                print("Aviso: no pude reponer la sesión guardada:", e)

    def guardar_sesiones(self):
        try:
            cs = [c for c in self.ctx.cookies() if any(d in c["domain"] for d in self.DOMINIOS_SESION)]
            if cs:
                with open(self.SESIONES, "w", encoding="utf-8") as fh:
                    json.dump(cs, fh)
        except Exception:
            pass

    def pedir(self, origen, ruta):
        if not self.ctx:
            return pedir(origen + ruta)
        pg = self.paginas.get(origen)
        if pg is None:
            pg = self.ctx.new_page()
            pg.goto(origen, wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(6000)
            try:
                pg.mouse.wheel(0, 1500); pg.wait_for_timeout(2000)
            except Exception:
                pass
            self.paginas[origen] = pg
        try:
            st, url, txt = pg.evaluate("""async (u) => {
                const r = await fetch(u, {credentials: 'include'});
                return [r.status, r.url, await r.text()];
            }""", ruta)
            if st == 403:  # la tienda pidió "calentar" la sesión: recargar y reintentar una vez
                pg.reload(wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(8000)
                st, url, txt = pg.evaluate("""async (u) => {
                    const r = await fetch(u, {credentials: 'include'});
                    return [r.status, r.url, await r.text()];
                }""", ruta)
            return st, url, txt
        except Exception as e:
            return 0, origen + ruta, str(e)

    def navegar(self, url):
        """Abre la URL como una persona (carga la página completa) y devuelve su __NEXT_DATA__."""
        if not self.ctx:
            return pedir(url)
        pg = self.paginas.get("_nav")
        if pg is None:
            pg = self.ctx.new_page()
            self.paginas["_nav"] = pg
        try:
            resp = pg.goto(url, wait_until="domcontentloaded", timeout=60000)
            st = resp.status if resp else 0
            if st == 403:
                pg.wait_for_timeout(5000)
                resp = pg.reload(wait_until="domcontentloaded", timeout=60000)
                st = resp.status if resp else 0
            datos = pg.evaluate("() => { const e = document.getElementById('__NEXT_DATA__'); return e ? e.textContent : ''; }")
            return st, pg.url, f'<script id="__NEXT_DATA__">{datos}</script>' if datos else pg.content()
        except Exception as e:
            return 0, url, str(e)

    def cerrar(self):
        if self.ctx:
            self.guardar_sesiones()
            try:
                self.ctx.close()
                self.pw.stop()
            except Exception:
                pass


NAV = None


# ---------- tiendas ----------
def sku_falabella(o):
    for campo in ("tiendaUrl", "knasta", "foto"):
        v = o.get(campo, "")
        if "falabella" not in v:
            continue
        if campo == "foto":
            m = re.search(r"falabellaCL/(\d+)", v)
        else:
            m = re.search(r"/(\d{5,})(?:/[^/]*)?/?$", v) or re.search(r"/product/(\d+)", v)
        if m:
            return m.group(1)
    return None


def revisar_falabella(sku, url_tienda=None):
    r = _revisar_falabella(sku)
    if r.get("motivo") in ("ya no existe en la tienda", "la búsqueda llevó a otro producto"):
        # confirmar en la página del producto: la guardada (concluyente) o la armada con el código (no concluyente si da 404)
        propia = bool(url_tienda and "/product/" in url_tienda)
        ruta = re.sub(r"^https?://[^/]+", "", url_tienda) if propia else f"/falabella-cl/product/{sku}"
        r2 = _revisar_falabella(sku, ruta)
        if r2["estado"] == "sacar" and r2.get("motivo") == "ya no existe en la tienda" and not propia:
            return {"estado": "error", "motivo": "no se pudo confirmar si existe"}
        return r2 if r2["estado"] != "error" else {"estado": "error", "motivo": "no se pudo confirmar si existe"}
    return r


def _revisar_falabella(sku, ruta=None):
    st, url, html = NAV.navegar("https://www.falabella.com" + (ruta or "/falabella-cl/search?Ntt=" + urllib.parse.quote(sku)))
    if ruta and (st == 404 or "/notFound" in (url or "")):
        return {"estado": "sacar", "motivo": "ya no existe en la tienda"}
    if st != 200:
        return {"estado": "error", "motivo": f"Falabella respondió {st}"}
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return {"estado": "error", "motivo": "Falabella sin datos (¿cambió la página o bloqueó?)"}
    pp = json.loads(m.group(1)).get("props", {}).get("pageProps", {})
    pd = pp.get("productData")
    if not pd:
        if ruta and st == 404:
            return {"estado": "sacar", "motivo": "ya no existe en la tienda"}
        if not ruta and ("/search" in (url or "") or "searchItemList" in html or "noResult" in html):
            return {"estado": "sacar", "motivo": "ya no existe en la tienda"}
        return {"estado": "error", "motivo": "Falabella devolvió una página sin datos del producto"}
    vs = pd.get("variants") or []
    if not vs:
        return {"estado": "error", "motivo": "producto sin variantes"}
    ids = {str(pd.get("id", ""))} | {str(x.get("id", "")) for x in vs}
    if not ruta and sku not in ids and sku not in (url or ""):
        return {"estado": "error", "motivo": "la búsqueda llevó a otro producto"}
    v = next((x for x in vs if str(x.get("id")) == sku), vs[0])
    comprables = sum(1 for x in vs if x.get("isPurchaseable"))
    precios, cmr = [], []
    for p in v.get("prices") or []:
        if p.get("crossed"):
            continue  # precio tachado
        val = p.get("price")
        val = val[0] if isinstance(val, list) and val else val
        n = num(val)
        if n:
            # el precio solo con tarjeta CMR no es el que paga cualquiera: va aparte, como "precio final con tarjeta"
            (cmr if "cmr" in str(p.get("type", "")).lower() else precios).append(n)
    precio = min(precios) if precios else None
    res = {"precio": precio, "variantes": f"{comprables}/{len(vs)}"}
    real = (url or "").split("?")[0].split("#")[0]
    if re.search(r"/product/[^/]+/[^/]+/[^/]+$", real):
        res["url"] = real  # p. ej. /falabella-cl/product/<producto>/<nombre>/<variante>
    if precio and cmr and min(cmr) < precio:
        res["extra"] = {"precio": min(cmr), "texto": "con tarjeta CMR"}
        res["pagos"] = [{"medio": "CMR", "texto": "con tarjeta CMR", "precio": min(cmr)}]
    if not v.get("isPurchaseable"):
        return dict(res, estado="sacar", motivo="sin stock")
    if len(vs) >= 4 and comprables / len(vs) < MIN_TALLAS:
        return dict(res, estado="sacar", motivo=f"quedan pocas tallas ({comprables} de {len(vs)})")
    if not precio:
        return dict(res, estado="error", motivo="no se encontró el precio")
    return dict(res, estado="ok")


def revisar_mercadolibre(url):
    ruta = re.sub(r"^https?://[^/]+", "", url)
    st, final, html = NAV.pedir("https://www.mercadolibre.cl", ruta)
    if st == 404:
        return {"estado": "sacar", "motivo": "ya no existe"}
    if st != 200:
        return {"estado": "error", "motivo": f"Mercado Libre respondió {st}"}
    m = re.search(r'itemprop="price"\s+content="([\d.]+)"', html) or re.search(r'"price":\s*(\d{4,8})', html)
    precio = int(float(m.group(1))) if m else None
    # 15 dic: Mercado Libre trae los textos "Publicación pausada" / "no está disponible" dentro de sus scripts en TODAS
    # las páginas, y el robot sacaba todas las ofertas de Meli. Ahora solo se mira el texto visible (sin <script>/<style>)
    # y la disponibilidad que la página declara (schema.org).
    visible = re.sub(r"<(script|style|noscript)\b[\s\S]*?</\1>", " ", html, flags=re.I).lower()
    dispo = re.search(r'schema\.org/(InStock|OutOfStock|Discontinued|SoldOut|LimitedAvailability|PreOrder)', html)
    en_stock = bool(dispo and dispo.group(1) in ("InStock", "LimitedAvailability"))
    if dispo and dispo.group(1) in ("OutOfStock", "Discontinued", "SoldOut"):
        return {"estado": "sacar", "motivo": "sin stock", "precio": precio}
    if re.search(r"publicaci[oó]n pausada|publicaci[oó]n finalizada|este producto no est[aá] disponible", visible) and not en_stock:
        return {"estado": "sacar", "motivo": "publicación pausada o finalizada", "precio": precio}
    if not re.search(r"comprar ahora|agregar al carrito", visible) and not en_stock:
        return {"estado": "sacar", "motivo": "sin botón de compra", "precio": precio}
    if not precio:
        return {"estado": "error", "motivo": "no se encontró el precio"}
    res = {"estado": "ok", "precio": precio}
    cup = cupon_meli(html, precio)
    if cup:
        res["extra"] = cup
    try:
        pagos = pagos_meli(html, precio)
    except Exception:
        pagos = []
    if cup:
        pagos.insert(0, {"medio": "Cupón", "texto": cup["texto"], "precio": cup["precio"]})
    if pagos:
        res["pagos"] = pagos
    return res


def cupon_meli(html, precio):
    """Lee el bloque "benefits" de la página: el mejor cupón disponible para cualquiera y el precio que queda.
    (20 dic: la página trae dos listas "coupons"; la buena es la de "benefits", con status "available" y discount.)"""
    b = html.find('"benefits":{')
    i = html.find('"coupons":[', b) if b >= 0 else -1
    if i < 0:
        return None
    try:
        lista, _ = json.JSONDecoder().raw_decode(html[i + len('"coupons":'):])
    except Exception:
        return None
    mejor = None
    if isinstance(lista, list) and lista and not os.path.exists(os.path.join(CARPETA, "meli-cupones-muestra.txt")):
        try:  # una muestra de cómo vienen los cupones, para ajustar la lectura si Meli cambia el formato
            with open(os.path.join(CARPETA, "meli-cupones-muestra.txt"), "w", encoding="utf-8") as fh:
                fh.write(json.dumps(lista[:3], ensure_ascii=False, indent=1))
        except Exception:
            pass
    for c in lista if isinstance(lista, list) else []:
        estado = str(c.get("status") or "").lower()
        if estado in ("used", "expired", "unavailable", "inactive_by_user", "consumed", "not_applicable"):
            continue
        if c.get("restrictions") and any(str(x).lower().find("first") >= 0 or str(x).lower().find("primera") >= 0
                                         for x in (c.get("restrictions") if isinstance(c.get("restrictions"), list) else [c.get("restrictions")])):
            continue  # cupones solo para primera compra u otras condiciones personales: no aplican a cualquiera
        d = c.get("discount") or {}
        base = num((c.get("base_price") or {}).get("value")) or precio
        valor = float(d.get("value") or 0)
        rebaja = base * valor / 100 if d.get("mode") in ("percentage", "percent") else valor
        tope = num(((d.get("cap") or {}).get("value")))
        if tope:
            rebaja = min(rebaja, tope)
        final = int(round(base - rebaja))
        if rebaja >= 500 and final < precio and (mejor is None or final < mejor["precio"]):
            etiqueta = re.sub(r"^\$ ?[\d.]+ con ", "", str(c.get("label") or "cupón")).strip()
            etiqueta = re.sub(r"^[Cc]up[oó]n por ", "cupón por ", etiqueta)
            mejor = {"precio": final, "texto": ("con " + etiqueta[:60].lower()) if etiqueta.lower().startswith("cup") else f"con cupón ({etiqueta[:50]})"}
    return mejor


def pagos_meli(html, precio):
    """Descuentos por medio de pago que muestra Meli junto al precio (ej. "$ 2000 OFF Dinero disponible en Mercado Pago",
    "$ 50000 OFF BCI", "10% OFF Copec Pay"). Devuelve [{medio, texto, precio?}]. Si el monto no se puede aplicar
    directo al producto (tope o compra mínima), va sin precio final: "ver condiciones en la tienda"."""
    textos = re.findall(r'"text":"([^"]{3,90}OFF[^"]{2,60})","color":"[A-Z_]+","bg_color":"[A-Z_]+"[^}]*"is_bank_discount":true', html)
    textos += re.findall(r'"payment_method":"([^"]{3,120})"', html)
    pagos, vistos = [], set()
    for t in textos:
        t = t.replace("\\u002F", "/").strip()
        m = re.match(r"^(?:Hasta )?(\$ ?[\d.]+|\d{1,2} ?%) OFF (?:con |en |pagando con )?(.+)$", t, re.I)
        if not m:
            continue
        monto, medio = m.group(1), m.group(2).strip()
        medio = "Mercado Pago" if re.search(r"mercado pago", medio, re.I) else medio
        if medio.lower() in vistos:
            continue
        vistos.add(medio.lower())
        cuanto = num(monto)
        p = {"medio": medio[:30]}
        if "%" in monto:
            p["texto"] = f"{cuanto}% menos pagando con {medio}"
            p["precio"] = int(round(precio * (1 - cuanto / 100)))
        elif cuanto and cuanto < precio * 0.5:
            extra = " (con dinero en tu cuenta)" if medio == "Mercado Pago" else ""
            p["texto"] = f"{pesos(cuanto)} menos pagando con {medio}{extra}"
            p["precio"] = precio - cuanto
        else:
            p["texto"] = f"Promo con {medio} (hasta {pesos(cuanto)} de descuento; ver condiciones en la tienda)"
        pagos.append(p)
    return pagos[:4]


# ---------- GitHub ----------
def gh_bajar(token, exigir=False):
    if exigir and not token:
        raise SystemExit("falta el token")
    cab = {"Accept": "application/vnd.github+json"}
    if token:
        cab["Authorization"] = f"Bearer {token}"
    st, _, txt = pedir(f"https://api.github.com/repos/{REPO}/contents/{ARCHIVO}", cab)
    if st == 401 and token and not exigir:
        print("Aviso: el token de GitHub de robot.env no funciona (401). Sigo sin token solo para leer;"
              " para subir cambios hay que corregirlo con: py robot.py --configurar\n")
        st, _, txt = pedir(f"https://api.github.com/repos/{REPO}/contents/{ARCHIVO}",
                           {"Accept": "application/vnd.github+json"})
    if st != 200:
        raise SystemExit(f"No pude bajar {ARCHIVO} de GitHub (respuesta {st}). ¿Token correcto?")
    d = json.loads(txt)
    return json.loads(base64.b64decode(d["content"]).decode("utf-8")), d["sha"]


def gh_subir(token, ofertas, sha, mensaje):
    contenido = json.dumps(ofertas, ensure_ascii=False, indent=1) + "\n"
    cuerpo = json.dumps({
        "message": mensaje,
        "content": base64.b64encode(contenido.encode("utf-8")).decode(),
        "sha": sha,
        "committer": {"name": "La Pillé", "email": "holalapille@gmail.com"},
    }).encode()
    st, _, txt = pedir(f"https://api.github.com/repos/{REPO}/contents/{ARCHIVO}",
                       {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                        "Content-Type": "application/json"}, cuerpo, "PUT")
    if st not in (200, 201):
        raise SystemExit(f"No pude subir {ARCHIVO} a GitHub (respuesta {st}): {txt[:200]}")


def gh_subir_archivo(token, ruta, texto, mensaje):
    """Crea o reemplaza un archivo del repo (lee su sha primero)."""
    cab = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "Content-Type": "application/json"}
    st, _, txt = pedir(f"https://api.github.com/repos/{REPO}/contents/{ruta}", cab)
    sha = json.loads(txt).get("sha") if st == 200 else None
    cuerpo = {"message": mensaje, "content": base64.b64encode(texto.encode("utf-8")).decode(),
              "committer": {"name": "La Pillé", "email": "holalapille@gmail.com"}}
    if sha:
        cuerpo["sha"] = sha
    st, _, txt = pedir(f"https://api.github.com/repos/{REPO}/contents/{ruta}", cab, json.dumps(cuerpo).encode(), "PUT")
    return st in (200, 201)


# ---------- Tendencias de Mercado Libre (una vez por semana) ----------
RUIDO_TENDENCIA = re.compile(r"casino|pistola|umarex|shilajit|perro|gato|inmueble|departamento|arriendo|gift ?card|fruna|"
                             r"easy off|starlink|remolque|repuesto|neumatic|neumátic|^hombre$|^mujer$|^ni[ñn]os?$", re.I)
SECCIONES_TENDENCIA = {"MAYOR CRECIMIENTO": "búsqueda que más creció", "MÁS DESEADA": "búsqueda más deseada", "MÁS POPULAR": "búsqueda más popular"}


def tendencias_meli(token, prueba):
    """Los lunes (o si el archivo tiene más de 6 días) lee tendencias.mercadolibre.cl y actualiza herramientas/tendencias.json.
    Devuelve las búsquedas de la semana para priorizarlas."""
    actual = gh_json("herramientas/tendencias.json") or {}
    terminos = [t for t in actual.get("terminos", []) if t.get("fuente") == "ml"]
    try:
        semana = datetime.strptime(actual.get("semana", "2000-01-01"), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        semana = datetime(2000, 1, 1, tzinfo=timezone.utc)
    if (AHORA - semana).days < 6 or not NAV or not NAV.ctx:
        return [t["termino"] for t in terminos]
    pg = NAV.ctx.new_page()
    try:
        pg.goto("https://tendencias.mercadolibre.cl/", wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(4000)
        filas = pg.evaluate(r"""() => [...document.querySelectorAll('a[href*="#trend"]')].map(a => {
            const m = a.innerText.replace(/\s+/g, ' ').trim().match(/^(\d+)º (MAYOR CRECIMIENTO|MÁS DESEADA|MÁS POPULAR) (.*)$/);
            return m ? [m[2], +m[1], m[3]] : null; }).filter(Boolean)""")
    except Exception as e:
        print("Tendencias de Mercado Libre no disponibles:", e)
        filas = []
    finally:
        pg.close()
    nuevos, vistos = [], set()
    for seccion, n, termino in filas:
        t = termino.strip()
        if not t or t.lower() in vistos or RUIDO_TENDENCIA.search(t) or EXCLUIR.search(t) or n > 12:
            continue
        vistos.add(t.lower())
        nuevos.append({"termino": t[:1].upper() + t[1:], "fuente": "ml",
                       "detalle": f"{n}ª {SECCIONES_TENDENCIA.get(seccion, 'tendencia')} de la semana en Mercado Libre",
                       "palabras": [t.lower()]})
    if len(nuevos) < 5:
        print(f"Tendencias de Mercado Libre: solo {len(nuevos)} útiles; dejo las anteriores.")
        return [t["termino"] for t in terminos]
    datos = {"semana": AHORA.strftime("%Y-%m-%d"),
             "nota": "Lo más BUSCADO en Mercado Libre Chile esta semana (no lo más comprado). Lo actualiza el robot los lunes "
                     "desde tendencias.mercadolibre.cl. 'palabras' sirve para encontrar nuestras ofertas de ese producto.",
             "terminos": nuevos[:24]}
    print(f"Tendencias de Mercado Libre: {len(datos['terminos'])} búsquedas de la semana.")
    if not prueba and token:
        gh_subir_archivo(token, "herramientas/tendencias.json", json.dumps(datos, ensure_ascii=False, indent=1) + "\n",
                         f"Tendencias de Mercado Libre, semana del {AHORA.strftime('%d-%m-%Y')}")
    return [t["termino"] for t in datos["terminos"]]


# ---------- Telegram ----------
def tg_chat(cfg):
    if cfg.get("TELEGRAM_CHAT_ID"):
        return cfg["TELEGRAM_CHAT_ID"]
    tok = cfg.get("TELEGRAM_BOT_TOKEN")
    if not tok:
        return None
    st, _, txt = pedir(f"https://api.telegram.org/bot{tok}/getUpdates")
    if st != 200:
        try:
            desc = json.loads(txt).get("description", "")
        except Exception:
            desc = txt[:120]
        print(f"(Telegram respondió {st}: {desc})")
        return None
    for u in reversed(json.loads(txt).get("result", [])):
        chat = (u.get("message") or {}).get("chat") or {}
        if chat.get("type") == "private":
            cid = str(chat["id"])
            with open(os.path.join(CARPETA, "robot.env"), "a", encoding="utf-8") as f:
                f.write(f"\nTELEGRAM_CHAT_ID={cid}\n")
            return cid
    return None


def tg_avisar(cfg, texto):
    tok, chat = cfg.get("TELEGRAM_BOT_TOKEN"), tg_chat(cfg)
    if not tok or not chat:
        print("(No mandé el resumen a Telegram: falta el token del bot o escribirle /start al bot.)")
        return
    datos = urllib.parse.urlencode({"chat_id": chat, "text": texto[:4000],
                                    "disable_web_page_preview": "true"}).encode()
    pedir(f"https://api.telegram.org/bot{tok}/sendMessage", datos=datos, metodo="POST")


# =====================================================================
# Historias de Instagram (sin Claude): imágenes 1080x1920 con el estilo de la web, enviadas a Lucas por Telegram
# =====================================================================
SITIO_WEB = "https://lapille.cl"
HASHTAGS_FAL = "#Publicidad #CreatorsF #EnlaceReferido #OpiniónPersonal"
TEMA_DIA = {0: "tendencias", 2: "bajo20", 4: "lista", 5: "bajo20", 6: "lista"}  # lunes, miércoles, viernes, sábado, domingo
H_CSS = """<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800;900&display=swap" rel="stylesheet">
<style>*{box-sizing:border-box}body{margin:0;width:1080px;height:1920px;overflow:hidden;background:#141B2D;color:#fff;font-family:Inter,system-ui,sans-serif}
.pad{position:absolute;inset:0;padding:200px 80px 340px;display:flex;flex-direction:column}.marca{display:flex;align-items:center;gap:18px;font-size:44px;font-weight:900;letter-spacing:-.03em}
.logo{width:72px;height:72px;border-radius:18px;background:#22304D;display:flex;align-items:center;justify-content:center}
.logo i{width:42px;height:14px;border-radius:7px;background:#8FD0A6;position:relative;display:block}
.logo i:before{content:"";position:absolute;left:-4px;top:-7px;width:28px;height:28px;border-radius:50%;background:#fff}
.kick{margin-top:48px;font-size:34px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:#8FD0A6}
h1{margin:14px 0 0;font-size:84px;line-height:1.02;font-weight:900;letter-spacing:-.04em}
.card{margin-top:44px;background:#fff;color:#141B2D;border-radius:40px;overflow:hidden}
.foto{height:540px;background:#fff;display:flex;align-items:center;justify-content:center;position:relative}
.foto img{max-width:88%;max-height:500px;object-fit:contain}
.tag{position:absolute;left:32px;top:32px;background:#141B2D;color:#8FD0A6;font-weight:900;font-size:36px;padding:12px 26px;border-radius:999px}
.info{padding:34px 44px 44px;border-top:2px solid #EEF0F4}.nombre{font-size:42px;font-weight:700;line-height:1.2}
.precios{margin-top:18px;display:flex;align-items:baseline;gap:22px}.precio{font-size:104px;font-weight:900;letter-spacing:-.04em}
.hab{font-size:44px;color:#8A93A6;text-decoration:line-through}.ahorro{margin-top:6px;font-size:38px;font-weight:800;color:#1F7A4D}
.cupon{margin-top:18px;background:#FFF4E4;color:#7A3D00;border-radius:22px;padding:18px 26px;font-size:36px;font-weight:800}
.pie{margin-top:auto;padding-top:30px;font-size:38px;font-weight:700;color:#C3CAD6}
.pie b{color:#fff}.hash{margin-top:14px;font-size:26px;color:#8A93A6}
.lista{margin-top:40px;display:flex;flex-direction:column;gap:22px}
.fila{background:#1E2740;border-radius:28px;padding:26px 30px;display:flex;align-items:center;gap:26px}
.fila img{width:140px;height:140px;border-radius:20px;background:#fff;object-fit:contain;flex:none}
.fila .t{font-size:38px;font-weight:800;line-height:1.15}.fila .s{margin-top:6px;font-size:30px;font-weight:600;color:#C3CAD6}
.pill{display:inline-block;margin-top:10px;font-size:28px;font-weight:800;padding:6px 16px;border-radius:999px}
.p-buy{background:#E4F4EA;color:#0B5A2E}.p-ok{background:#E8EEFA;color:#1E3A78}.p-none{background:#2B3654;color:#C3CAD6}
.grid{margin-top:40px;display:grid;grid-template-columns:1fr 1fr;gap:24px}.g{background:#fff;color:#141B2D;border-radius:30px;overflow:hidden}
.g .im{height:290px;display:flex;align-items:center;justify-content:center}.g img{max-width:86%;max-height:260px;object-fit:contain}
.g .tx{padding:18px 24px 24px;border-top:2px solid #EEF0F4}.g .p{font-size:52px;font-weight:900;letter-spacing:-.03em}.g .n{font-size:26px;font-weight:600;line-height:1.25;height:64px;overflow:hidden}
.corazon{margin-top:60px;font-size:240px;line-height:1;color:#E0245E}.big{font-size:44px;line-height:1.35;color:#C3CAD6;margin-top:30px}.big b{color:#fff}
</style>"""


def _h(s):
    return (str(s or "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _marca():
    return '<div class="marca"><span class="logo"><i></i></span>La Pillé</div>'


def _es_fal(o):
    return "falabella" in (o.get("tiendaUrl", "") + o.get("link", ""))


def historia_producto(o, n, total):
    ahorro = (o.get("habitual") or 0) - o["precio"]
    ex = o.get("extra") or {}
    cupon = f'<div class="cupon">Queda en {pesos(ex["precio"])} {_h(ex.get("texto", ""))}</div>' if ex.get("precio") and ex["precio"] < o["precio"] else ""
    pille = o.get("veredicto") == "compra"
    return f"""<!doctype html><html><head><meta charset="utf-8">{H_CSS}</head><body><div class="pad">{_marca()}
<div class="kick">{'Pillé del día' if pille else 'Buen precio verificado'} · {n}/{total}</div>
<div class="card"><div class="foto"><img src="{_h(o.get('foto'))}"><span class="tag">{'🔥 Pillé' if pille else 'Buen precio'}</span></div>
<div class="info"><div class="nombre">{_h(o['nombre'][:80])}</div>
<div class="precios"><span class="precio">{pesos(o['precio'])}</span>{f'<span class="hab">{pesos(o["habitual"])}</span>' if ahorro > 0 else ''}</div>
{f'<div class="ahorro">Ahorras {pesos(ahorro)} vs. su precio habitual</div>' if ahorro > 0 else ''}{cupon}</div></div>
<div class="pie">Verificado con su historial de 90 días · <b>Toca el link 👇</b></div>
{f'<div class="hash">{HASHTAGS_FAL}</div>' if _es_fal(o) else ''}</div></body></html>"""


def historia_tendencias(terminos, ofertas):
    filas = []
    for t in terminos:
        ps = [w.lower() for w in t.get("palabras", [t["termino"]])]
        cand = [o for o in ofertas if any(w in o.get("nombre", "").lower() for w in ps)]
        cand.sort(key=lambda o: (o.get("veredicto") != "compra", o["precio"] / max(o.get("habitual") or o["precio"], 1)))
        if cand:
            o = cand[0]
            pill = f'<span class="pill {"p-buy" if o.get("veredicto") == "compra" else "p-ok"}">{"🔥 Hoy a buen precio" if o.get("veredicto") == "compra" else "👍 Buen precio"} · {pesos(o["precio"])}</span>'
            img = f'<img src="{_h(o.get("foto"))}">'
        else:
            pill, img = '<span class="pill p-none">Sin oferta real hoy</span>', ""
        filas.append(f'<div class="fila">{img}<div><div class="t">{_h(t["termino"])}</div><div class="s">{_h(t.get("detalle", ""))}</div>{pill}</div></div>')
        if len(filas) == 4:
            break
    return f"""<!doctype html><html><head><meta charset="utf-8">{H_CSS}</head><body><div class="pad">{_marca()}
<div class="kick">Lo más buscado esta semana</div><h1>¿Conviene comprarlo hoy?</h1><div class="lista">{''.join(filas)}</div>
<div class="pie">Todo el ranking con su veredicto · <b>Toca el link 👇</b></div></div></body></html>"""


def historia_bajo20(ofertas):
    xs = sorted([o for o in ofertas if o["precio"] < 20000 and o.get("foto")],
                key=lambda o: (o.get("veredicto") != "compra", o["precio"] / max(o.get("habitual") or o["precio"], 1)))[:4]
    if len(xs) < 4:
        return None
    gs = "".join(f'<div class="g"><div class="im"><img src="{_h(o.get("foto"))}"></div><div class="tx"><div class="p">{pesos(o["precio"])}</div>'
                 f'<div class="n">{_h(o["nombre"][:60])}</div></div></div>' for o in xs)
    return f"""<!doctype html><html><head><meta charset="utf-8">{H_CSS}</head><body><div class="pad">{_marca()}
<div class="kick">Regalos con presupuesto</div><h1>Bajo $20.000 y con descuento real</h1><div class="grid">{gs}</div>
<div class="pie">Más regalos bajo $20 mil · <b>Toca el link 👇</b></div></div></body></html>"""


def historia_lista():
    return f"""<!doctype html><html><head><meta charset="utf-8">{H_CSS}</head><body><div class="pad">{_marca()}
<div class="kick">Nuevo en La Pillé</div><h1>Arma tu lista de deseos y compártela.</h1><div class="corazon">♥</div>
<div class="big">Marca con ♥ lo que te gusta y mándale el link a quien te va a regalar.<br><br><b>Son todas ofertas reales, verificadas con su historial de precios. Así que no hay excusa 😉</b></div>
<div class="pie">Arma la tuya · <b>Toca el link 👇</b></div></div></body></html>"""


def tg_foto(cfg, ruta, caption):
    tok, chat = cfg.get("TELEGRAM_BOT_TOKEN"), tg_chat(cfg)
    if not tok or not chat:
        return False
    limite = "----lapille" + str(int(time.time()))
    partes = []
    for k, v in (("chat_id", str(chat)), ("caption", caption[:1000])):
        partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="document"; filename="{os.path.basename(ruta)}"\r\n'
                  f'Content-Type: image/png\r\n\r\n'.encode() + open(ruta, "rb").read() + b"\r\n")
    partes.append(f"--{limite}--\r\n".encode())
    st, _, _ = pedir(f"https://api.telegram.org/bot{tok}/sendDocument", {"Content-Type": f"multipart/form-data; boundary={limite}"},
                     b"".join(partes), "POST", 60)
    return st == 200


def resumen_corto(resumen, quedan, nuevas, salen, reparados):
    """Lo esencial para Telegram: números, avisos que piden acción y lo mejor del día. El detalle va a robot-ultimo.log."""
    vig = sum(1 for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA)
    ofs = [o for o in nuevas if o.get("veredicto") != "espera"]
    esp = [o for o in nuevas if o.get("veredicto") == "espera"]
    meli = sum(1 for o in ofs if "mercadolibre" in o.get("tiendaUrl", ""))
    alertas = [l.strip() for l in resumen if any(k in l for k in ("🔑", "⚠", "FRENO"))]
    l = [resumen[0], f"{'✅' if vig >= PISO_VIGENTES else '🟡'} {vig} ofertas vigentes (piso {PISO_VIGENTES}, meta {META_VIGENTES})",
         f"➕ {len(ofs)} nuevas ({meli} de Meli) · ➖ {len(salen)} salen · ⏳ {len(esp)} en espera" + (f" · 🔗 {reparados} links reparados" if reparados else "")]
    if alertas:
        l += ["", "👉 Necesito que hagas algo:"] + alertas
    top = sorted(ofs, key=lambda o: (o["veredicto"] != "compra", o["precio"] / max(o.get("habitual") or o["precio"], 1)))[:5]
    if DIAG.get("fotos_rotas"):
        l.append(f"🖼 {DIAG['fotos_rotas']} ofertas con la foto rota en la web (según la revisión de la mañana). Cuéntale a Claude.")
    if top:
        l += ["", "Lo mejor de hoy:"] + [f"{'🔥' if o['veredicto'] == 'compra' else '👍'} {o['nombre'][:42]}: {pesos(o['precio'])} "
                                         f"(−{round((1 - o['precio'] / max(o.get('habitual') or o['precio'], 1)) * 100)}%)" for o in top]
    l += ["", "Detalle completo: robot-ultimo.log"]
    return "\n".join(l)


def generar_historias(ofertas, cfg, enviar=True):
    """Arma 3 historias de producto (Pillé del día, sin repetir en 7 días) + 1 temática según el día, y se las manda a Lucas."""
    if not NAV or not NAV.ctx:
        return
    hoy = datetime.now()
    carpeta = os.path.join(CARPETA, "historias", hoy.strftime("%Y-%m-%d"))
    os.makedirs(carpeta, exist_ok=True)
    reg_ruta = os.path.join(CARPETA, "historias", "registro.json")
    try:
        registro = json.load(open(reg_ruta, encoding="utf-8"))
    except Exception:
        registro = {}
    corte = (hoy - timedelta(days=7)).strftime("%Y-%m-%d")
    registro = {k: v for k, v in registro.items() if v >= corte}
    vig = [o for o in ofertas if (fecha(o.get("vence", "")) or AHORA) > AHORA and o.get("veredicto") != "espera" and o.get("foto")]
    cand = [o for o in vig if o["id"] not in registro]
    cand.sort(key=lambda o: (o.get("veredicto") != "compra", not o.get("extra"), o["precio"] / max(o.get("habitual") or o["precio"], 1)))
    # mezcla de tiendas (Lucas, 15 dic: Meli mayoría): alterna Meli y Falabella, empezando por Meli si hay
    c_mel = [o for o in cand if not _es_fal(o)]
    c_fal = [o for o in cand if _es_fal(o)]
    productos = []
    while len(productos) < 3 and (c_mel or c_fal):
        for grupo in (c_mel, c_fal):
            if grupo and len(productos) < 3:
                productos.append(grupo.pop(0))
    piezas = [(f"{i + 1:02d}-oferta.png", historia_producto(o, i + 1, len(productos)), o["link"], o) for i, o in enumerate(productos)]
    tema = TEMA_DIA.get(hoy.weekday())
    if tema == "tendencias":
        terminos = (gh_json("herramientas/tendencias.json") or {}).get("terminos", [])
        if terminos:
            piezas.append(("04-tendencias.png", historia_tendencias(terminos, vig), f"{SITIO_WEB}/tendencias.html", None))
    elif tema == "bajo20":
        h = historia_bajo20(vig)
        if h:
            piezas.append(("04-bajo-20-mil.png", h, f"{SITIO_WEB}/guias/regalos-navidad-bajo-20000.html", None))
    elif tema == "lista":
        piezas.append(("04-lista-de-deseos.png", historia_lista(), f"{SITIO_WEB}/#ofertas", None))
    pg = NAV.ctx.new_page()
    hechas = []
    try:
        pg.set_viewport_size({"width": 1080, "height": 1920})
        for nombre, html, link, o in piezas:
            pg.set_content(html, wait_until="networkidle", timeout=60000)
            pg.wait_for_timeout(800)
            ruta = os.path.join(carpeta, nombre)
            pg.screenshot(path=ruta, clip={"x": 0, "y": 0, "width": 1080, "height": 1920})
            hechas.append((ruta, link, o))
    except Exception as e:
        print("Historias: no pude generar las imágenes:", e)
    finally:
        pg.close()
    if not hechas:
        return
    print(f"Historias de Instagram: {len(hechas)} en {carpeta}")
    if enviar:
        links = [f"{i}. {link}" + (" (Falabella: los hashtags ya van en la imagen)" if o and _es_fal(o) else "")
                 for i, (ruta, link, o) in enumerate(hechas, 1)]
        if not tg_grupo(cfg, [r for r, _, _ in hechas], f"📲 Historias de hoy ({len(hechas)}), en orden"):
            for ruta, link, o in hechas:
                tg_foto(cfg, ruta, f"Link para el sticker:\n{link}")
        tg_avisar(cfg, "🔗 Links para el sticker de cada historia:\n" + "\n".join(links))
    for _, _, o in hechas:
        if o:
            registro[o["id"]] = hoy.strftime("%Y-%m-%d")
    with open(reg_ruta, "w", encoding="utf-8") as f:
        json.dump(registro, f)


# =====================================================================
# Carruseles semanales para TikTok (1080x1920) e Instagram (1080x1350), sin Claude
# lunes: lo más buscado · miércoles: bajo $20 mil · viernes: las 5 Pillé de la semana · domingo: lista de espera
# =====================================================================
# 20 dic (Lucas): carrusel TODOS los días; en TikTok rinde mucho más el carrusel de fotos con sonido en tendencia.
# 27 dic (Lucas): martes "Para niños" y sábado "Liquidación de verano" (ropa y calzado) en vez de mínimos y extra.
CARRUSEL_DIA = {0: "tendencias", 1: "ninos", 2: "bajo20", 3: "categoria", 4: "semana", 5: "liquidacion", 6: "espera"}
CATS_ROTACION = ["Moda y accesorios", "Calzado", "Niños y juguetes", "Belleza y perfumes", "Deporte y aire libre", "Hogar y cocina"]
HASH_TT = "#ofertas #ofertaschile #descuentos #chile #regalos #compras"
FORMATOS = {"tiktok": (1920, 220, 400, 170), "instagram": (1350, 110, 100, 90)}  # alto, margen arriba, abajo, derecha
C_CSS = """<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800;900&display=swap" rel="stylesheet">
<style>*{box-sizing:border-box}body{margin:0;width:1080px;height:var(--h);overflow:hidden;font-family:Inter,system-ui,sans-serif}
.s{position:absolute;inset:0;padding:var(--t) var(--r) var(--b) 84px;display:flex;flex-direction:column}
.navy{background:#141B2D;color:#fff}.mint{background:#BFE8CE;color:#141B2D}.pink{background:#E0245E;color:#fff}.cream{background:#FFDDA8;color:#141B2D}
.top{display:flex;justify-content:space-between;align-items:center}
.marca{display:flex;align-items:center;gap:16px;font-size:40px;font-weight:900;letter-spacing:-.03em}
.logo{width:64px;height:64px;border-radius:16px;background:#141B2D;display:flex;align-items:center;justify-content:center}.navy .logo,.pink .logo{background:#22304D}
.logo i{width:38px;height:12px;border-radius:6px;background:#8FD0A6;position:relative;display:block}
.logo i:before{content:"";position:absolute;left:-3px;top:-6px;width:25px;height:25px;border-radius:50%;background:#fff}
.num{font-size:28px;font-weight:800;padding:10px 22px;border-radius:999px;background:rgba(20,27,45,.12)}.navy .num,.pink .num{background:rgba(255,255,255,.15)}
.kick{margin-top:auto;display:inline-flex;align-self:flex-start;font-size:30px;font-weight:900;letter-spacing:.06em;text-transform:uppercase;padding:12px 26px;border-radius:999px;background:#E0245E;color:#fff}
h1{margin:26px 0 0;font-size:108px;line-height:.98;font-weight:900;letter-spacing:-.045em}h1 em{font-style:normal;color:#8FD0A6}
.sub{margin-top:26px;font-size:42px;line-height:1.3;font-weight:600;opacity:.8}
.desl{margin-top:auto;align-self:flex-start;font-size:36px;font-weight:900;background:#8FD0A6;color:#141B2D;padding:20px 34px;border-radius:999px}
.card{margin-top:34px;background:#fff;color:#141B2D;border-radius:44px;overflow:hidden;display:flex;flex-direction:column;flex:1;min-height:0;box-shadow:0 30px 60px rgba(10,14,30,.18)}
.foto{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;position:relative;background:#fff}
.foto img{max-width:84%;max-height:88%;object-fit:contain}
.tag{position:absolute;left:28px;top:28px;font-weight:900;font-size:34px;padding:12px 24px;border-radius:999px;background:#141B2D;color:#8FD0A6}.tag.ok{background:#E8EEFA;color:#1E3A78}
.info{padding:30px 40px 38px;border-top:2px solid #EEF0F4}.nombre{font-size:38px;font-weight:700;line-height:1.2;max-height:92px;overflow:hidden}
.precios{margin-top:14px;display:flex;align-items:baseline;gap:20px}.precio{font-size:100px;font-weight:900;letter-spacing:-.04em;line-height:1}
.hab{font-size:42px;color:#8A93A6;text-decoration:line-through}.ahorro{margin-top:10px;font-size:36px;font-weight:800;color:#1F7A4D}
.min{margin-top:8px;font-size:32px;font-weight:800;color:#E0245E}
.cupon{margin-top:14px;background:#FFF4E4;color:#7A3D00;border-radius:20px;padding:14px 22px;font-size:32px;font-weight:800}
.hash{margin-top:16px;font-size:24px;opacity:.7}
.termino{margin-top:30px;font-size:82px;font-weight:900;letter-spacing:-.04em;line-height:1}.det{margin-top:14px;font-size:36px;font-weight:600;opacity:.75}
.nada{margin-top:40px;background:rgba(255,255,255,.1);border-radius:40px;padding:50px 44px;font-size:48px;font-weight:800;line-height:1.25}.nada small{display:block;margin-top:18px;font-size:34px;font-weight:600;opacity:.8}
.cta{margin-top:auto;display:flex;flex-direction:column;gap:20px}.cta div{font-size:44px;font-weight:900;padding:26px 34px;border-radius:28px;background:#fff;color:#141B2D}.cta div:nth-child(2){background:#141B2D;color:#fff}
.web{margin-top:24px;font-size:34px;font-weight:800;opacity:.9}
.tag.esp{background:#FFF0DD;color:#7A3D00}.hoy{margin-top:12px;font-size:36px;font-weight:700;color:#5B6478}.hoy b{color:#141B2D}
.obj{margin-top:16px;background:#141B2D;color:#fff;border-radius:24px;padding:20px 26px}.obj span{display:block;font-size:30px;font-weight:800;color:#8FD0A6}.obj b{font-size:84px;font-weight:900;letter-spacing:-.04em;line-height:1.05}
</style>"""


def _slide(cls, cuerpo, i, n, fmt):
    h, t, b, r = FORMATOS[fmt]
    return (f'<!doctype html><html><head><meta charset="utf-8">{C_CSS}</head><body style="--h:{h}px;--t:{t}px;--b:{b}px;--r:{r}px">'
            f'<div class="s {cls}"><div class="top">{_marca()}<span class="num">{i}/{n}</span></div>{cuerpo}</div></body></html>')


def _c_producto(o, kick):
    ahorro = (o.get("habitual") or 0) - o["precio"]
    pille = o.get("veredicto") == "compra"
    ex = o.get("extra") or {}
    if not ex:
        ps = sorted([p for p in o.get("pagos", []) if p.get("precio")], key=lambda p: p["precio"])
        if ps:
            ex = {"precio": ps[0]["precio"], "texto": "con cupón" if ps[0]["medio"] == "Cupón" else "pagando con " + ps[0]["medio"]}
    minimo = o.get("minimo") or 0
    tag = '<span class="tag">🔥 Pillé</span>' if pille else '<span class="tag ok">Buen precio</span>'
    hab = '<span class="hab">' + pesos(o["habitual"]) + "</span>" if ahorro > 0 else ""
    extra = ""
    if ahorro > 0:
        extra += '<div class="ahorro">Ahorras ' + pesos(ahorro) + " vs. su precio habitual</div>"
    if minimo and o["precio"] <= minimo * 1.03:
        extra += '<div class="min">Su precio más bajo en 90 días</div>'
    if ex.get("precio") and ex["precio"] < o["precio"]:
        extra += '<div class="cupon">Queda en ' + pesos(ex["precio"]) + " " + _h(ex.get("texto", "")) + "</div>"
    if _es_fal(o):
        extra += '<div class="hash">' + HASHTAGS_FAL + "</div>"
    return ('<div class="card"><div class="foto"><img src="' + _h(o.get("foto")) + '">' + tag + "</div>"
            '<div class="info"><div class="nombre">' + _h(o["nombre"][:90]) + "</div>"
            '<div class="precios"><span class="precio">' + pesos(o["precio"]) + "</span>" + hab + "</div>" + extra + "</div></div>")


def _c_espera(o):
    mp = o.get("minimo") or 0
    return ('<div class="card"><div class="foto"><img src="' + _h(o.get("foto")) + '"><span class="tag esp">⏳ Espérate</span></div>'
            '<div class="info"><div class="nombre">' + _h(o["nombre"][:90]) + "</div>"
            '<div class="hoy">Hoy: <b>' + pesos(o["precio"]) + "</b>" + (" · hace poco estuvo a <b>" + pesos(mp) + "</b>" if mp else "") + "</div>"
            '<div class="obj"><span>Cómpralo bajo</span><b>' + pesos(o["objetivo"]) + "</b></div></div></div>")


def _c_cierre():
    return ('<h1 style="margin-top:auto">Todas verificadas con su <em>historial.</em></h1>'
            '<div class="cta" style="margin-top:60px"><div>Más ofertas: link en el perfil</div><div>Síguenos para no perderte las Pillé</div></div>'
            '<div class="web">lapille.cl · Telegram: @lapillecl</div>')


def _variadas(xs, n, por_cat=2):
    out, cats = [], {}
    for o in xs:
        c = o.get("categoria", "")
        if cats.get(c, 0) < por_cat:
            out.append(o)
            cats[c] = cats.get(c, 0) + 1
        if len(out) == n:
            break
    return out


def tienda_del_dia(tipo):
    """Tienda de cada carrusel (Lucas, 15 dic: Meli mayoría sin perder a Falabella donde paga 15%):
    lunes tendencias y domingo lista de espera = Meli; miércoles bajo $20 mil = Falabella (juguetes y regalos al 15%);
    viernes 5 Pillé = alterna cada semana."""
    if tipo in ("bajo20", "categoria"):
        return "falabella"
    if tipo == "semana":
        return "falabella" if datetime.now().isocalendar()[1] % 2 else "mercadolibre"
    return "mercadolibre"


def _una_tienda(xs, n, minimo=3, tienda=None, por_cat=2):
    """Creators F pide que las publicaciones con Falabella no nombren ni mezclen otras tiendas: cada carrusel
    lleva productos de UNA sola tienda: la del día si alcanza el mínimo; si no, la otra."""
    fal = [o for o in xs if _es_fal(o)]
    mel = [o for o in xs if not _es_fal(o)]
    if tienda:
        orden = (fal, mel) if tienda == "falabella" else (mel, fal)
    else:
        orden = (fal, mel) if xs and _es_fal(xs[0]) else (mel, fal)
    for grupo in orden:
        sel = _variadas(grupo, n, por_cat)
        if len(sel) >= minimo:
            return sel
    return _variadas(orden[0], n, por_cat)


def armar_carrusel(tipo, ofertas):
    """Devuelve (titulo, [(clase, cuerpo)], texto_publicacion, hay_falabella) o None si no hay material suficiente."""
    vig = [o for o in ofertas if (fecha(o.get("vence", "")) or AHORA) > AHORA and o.get("veredicto") != "espera" and o.get("foto")]
    ahorro = lambda o: o["precio"] / max(o.get("habitual") or o["precio"], 1)
    slides, prods = [], []
    if tipo == "semana":
        prods = _una_tienda(sorted([o for o in vig if o.get("veredicto") == "compra"], key=ahorro), 5, tienda=tienda_del_dia(tipo))
        if len(prods) < 3:
            return None
        titulo = f"Las {len(prods)} Pillé de la semana"
        slides.append(("navy", f'<div class="kick">Resumen de la semana</div><h1>Las {len(prods)} <em>Pillé</em> de la semana</h1>'
                               '<div class="sub">Las ofertas con el descuento más real, verificadas con 90 días de historial.</div><div class="desl" style="margin-top:60px">Desliza →</div>'))
        slides += [("mint" if i % 2 == 0 else "cream", _c_producto(o, "")) for i, o in enumerate(prods)]
        texto = (f"🔥 Las {len(prods)} Pillé de la semana en Chile: descuentos reales, revisados con su historial de precios de 90 días.\n"
                 "¿Cuál te llevarías? 👇\nTodas las ofertas: link en el perfil (lapille.cl)")
    elif tipo == "bajo20":
        prods = _una_tienda(sorted([o for o in vig if o["precio"] < 20000], key=lambda o: (o.get("veredicto") != "compra", ahorro(o))), 5,
                            tienda=tienda_del_dia(tipo))
        if len(prods) < 3:
            return None
        titulo = "Regalos bajo $20.000"
        slides.append(("pink", '<div class="kick" style="background:#141B2D">Regalos con presupuesto</div><h1>Bajo $20.000 y con descuento <em style="color:#141B2D">real</em></h1>'
                               '<div class="sub">Ideas que de verdad están más baratas que de costumbre.</div><div class="desl" style="margin-top:60px;background:#fff">Desliza →</div>'))
        slides += [("mint" if i % 2 == 0 else "cream", _c_producto(o, "")) for i, o in enumerate(prods)]
        texto = ("🎁 Regalos bajo $20.000 con descuento real. Revisamos el historial de 90 días de cada uno.\n"
                 "Guárdalo para tu próximo regalo 📌\nMás ideas: link en el perfil (lapille.cl)")
    elif tipo == "minimos":
        prods = _una_tienda(sorted([o for o in vig if o.get("minimo") and o["precio"] <= o["minimo"] * 1.01], key=ahorro), 5,
                            tienda=tienda_del_dia(tipo))
        if len(prods) < 3:
            return None
        titulo = "En su precio más bajo de 90 días"
        slides.append(("navy", '<div class="kick">Récord de precio</div><h1>Nunca estuvieron <em>tan baratos</em></h1>'
                               '<div class="sub">En su precio más bajo de los últimos 90 días. Si lo estabas esperando, es ahora.</div><div class="desl" style="margin-top:60px">Desliza →</div>'))
        slides += [("mint" if i % 2 == 0 else "cream", _c_producto(o, "")) for i, o in enumerate(prods)]
        texto = ("📉 En su precio más bajo de los últimos 90 días. Si lo estabas esperando, es ahora.\n"
                 "¿Cuál te llevarías? 👇\nTodas las ofertas: link en el perfil (lapille.cl)")
    elif tipo == "categoria":
        semana = datetime.now().isocalendar()[1]
        orden = CATS_ROTACION[semana % len(CATS_ROTACION):] + CATS_ROTACION[:semana % len(CATS_ROTACION)]
        for cat in orden:  # la categoría de la semana; si no alcanza, la siguiente
            prods = _una_tienda(sorted([o for o in vig if o.get("categoria") == cat], key=lambda o: (o.get("veredicto") != "compra", ahorro(o))), 5,
                                tienda=tienda_del_dia(tipo), por_cat=5)
            if len(prods) >= 3:
                break
        if len(prods) < 3:
            return None
        titulo = f"{cat}: ofertas reales"
        slides.append(("pink", f'<div class="kick" style="background:#141B2D">{_h(cat)}</div><h1>Lo mejor de <em style="color:#141B2D">{_h(cat.split(" y ")[0].lower())}</em> esta semana</h1>'
                               '<div class="sub">Descuentos de verdad, revisados con su historial de precios.</div><div class="desl" style="margin-top:60px;background:#fff">Desliza →</div>'))
        slides += [("mint" if i % 2 == 0 else "cream", _c_producto(o, "")) for i, o in enumerate(prods)]
        texto = (f"🛍️ {cat}: las mejores ofertas reales de esta semana, revisadas con 90 días de historial.\n"
                 "Guárdalo y compártelo con quien lo necesita 📌\nMás ofertas: link en el perfil (lapille.cl)")
    elif tipo in ("ninos", "liquidacion"):
        if tipo == "ninos":
            cats = ("Niños y juguetes",)
            titulo = "Para niños: ofertas reales"
            portada = ('<div class="kick" style="background:#141B2D">Para niños</div><h1>Regalos y cosas para los niños con descuento <em style="color:#141B2D">real</em></h1>'
                       '<div class="sub">Juguetes, ropa y lo que necesitan, revisado con 90 días de historial.</div>')
            texto = ("🧸 Para niños: juguetes, ropa y lo que necesitan, con descuento real. Revisamos 90 días de historial de cada uno.\n"
                     "Guárdalo y compártelo con quien tiene niños 📌\nMás ofertas: link en el perfil (lapille.cl)")
        else:
            cats = ("Moda y accesorios", "Calzado")
            titulo = "Liquidación de verano"
            portada = ('<div class="kick" style="background:#141B2D">Liquidación de verano</div><h1>Ropa y zapatos que bajaron <em style="color:#141B2D">de verdad</em></h1>'
                       '<div class="sub">No todo lo rebajado conviene. Estos sí: revisados con su historial de precios.</div>')
            texto = ("☀️ Liquidación de verano: ropa y zapatos que bajaron de verdad, revisados con 90 días de historial.\n"
                     "¿Cuál te llevarías? 👇\nMás ofertas: link en el perfil (lapille.cl)")
        prods = _una_tienda(sorted([o for o in vig if o.get("categoria") in cats], key=lambda o: (o.get("veredicto") != "compra", ahorro(o))), 5,
                            tienda=tienda_del_dia(tipo), por_cat=5)
        if len(prods) < 3:
            return None
        slides.append(("pink", portada + '<div class="desl" style="margin-top:60px;background:#fff">Desliza →</div>'))
        slides += [("mint" if i % 2 == 0 else "cream", _c_producto(o, "")) for i, o in enumerate(prods)]
    elif tipo == "extra":
        con_extra = [o for o in vig if o.get("extra") or any(p.get("precio") for p in o.get("pagos", []))]
        def final(o):
            ps = [p["precio"] for p in o.get("pagos", []) if p.get("precio")] + ([o["extra"]["precio"]] if o.get("extra") else [])
            return min(ps) / max(o.get("habitual") or o["precio"], 1)
        prods = _una_tienda(sorted(con_extra, key=final), 5, tienda=tienda_del_dia(tipo))
        if len(prods) < 3:
            return None
        titulo = "Con descuento extra"
        slides.append(("cream", '<div class="kick" style="background:#141B2D">Ahorro extra</div><h1>Ofertas que bajan <em style="color:#E0245E">todavía más</em></h1>'
                                '<div class="sub">Con cupón o pagando con cierto medio de pago. Te decimos cuánto queda.</div>'
                                '<div class="desl" style="margin-top:60px;background:#141B2D;color:#fff">Desliza →</div>'))
        slides += [("mint" if i % 2 == 0 else "cream", _c_producto(o, "")) for i, o in enumerate(prods)]
        texto = ("💳 Ofertas que bajan todavía más con cupón o pagando con cierto medio de pago. Revisa las condiciones en la tienda.\n"
                 "Guárdalo para tu próxima compra 📌\nTodas las ofertas: link en el perfil (lapille.cl)")
    elif tipo == "espera":
        esp = [o for o in ofertas if (fecha(o.get("vence", "")) or AHORA) > AHORA and o.get("veredicto") == "espera" and o.get("objetivo") and o.get("foto")]
        esp.sort(key=lambda o: -((o.get("habitual") or o["precio"]) - (o.get("minimo") or o["precio"])) / max(o["precio"], 1))
        prods = _variadas(esp, 5)
        if len(prods) < 3:
            return None
        titulo = "Lista de espera de la semana"
        slides.append(("cream", '<div class="kick" style="background:#141B2D">Lista de espera</div><h1>Todavía no es el <em style="color:#E0245E">momento</em></h1>'
                                '<div class="sub">Productos muy buscados que hoy están a su precio de siempre. Te decimos a qué precio vale la pena comprarlos.</div>'
                                '<div class="desl" style="margin-top:60px;background:#141B2D;color:#fff">Desliza →</div>'))
        slides += [("mint" if i % 2 == 0 else "navy", _c_espera(o)) for i, o in enumerate(prods)]
        slides.append(("pink", '<h1 style="margin-top:auto">Síguenos y te avisamos cuando <em style="color:#141B2D">bajen.</em></h1>'
                               '<div class="cta" style="margin-top:60px"><div>Lista de espera completa: link en el perfil</div><div>Guárdalo para no comprar caro</div></div>'
                               '<div class="web">lapille.cl · Telegram: @lapillecl</div>'))
        texto = ("⏳ Lista de espera de la semana: productos muy buscados que hoy están a su precio de siempre, y el precio al que vale la pena comprarlos.\n"
                 "Síguenos: cuando lleguen a ese precio, te avisamos 👀\nLista completa: link en el perfil (lapille.cl)")
        texto += f"\n\n{HASH_TT}"
        return titulo, slides, texto, False, prods
    else:
        terminos = (gh_json("herramientas/tendencias.json") or {}).get("terminos", [])[:5]
        if len(terminos) < 3:
            return None
        titulo = "Lo más buscado esta semana"
        slides.append(("navy", '<div class="kick">Lo más buscado en Chile</div><h1>¿Conviene <em>comprarlo</em> esta semana?</h1>'
                               '<div class="sub">Lo que más se está buscando, con nuestro veredicto según el historial de precios.</div><div class="desl" style="margin-top:60px">Desliza →</div>'))
        # una sola tienda por carrusel (ver _una_tienda): la que tenga oferta para más términos
        def _cands(t, grupo):
            ps = [w.lower() for w in t.get("palabras", [t["termino"]])]
            return sorted([o for o in grupo if any(w in o.get("nombre", "").lower() for w in ps)], key=lambda o: (o.get("veredicto") != "compra", ahorro(o)))
        v_fal, v_mel = [o for o in vig if _es_fal(o)], [o for o in vig if not _es_fal(o)]
        n_fal = sum(1 for t in terminos if _cands(t, v_fal))
        n_mel = sum(1 for t in terminos if _cands(t, v_mel))
        grupo = v_mel if (n_mel >= 3 or n_mel >= n_fal) else v_fal  # Meli primero (las tendencias son de Meli)
        for i, t in enumerate(terminos):
            cand = _cands(t, grupo)
            det = re.sub(r"\s+en Mercado Libre\b", " en Chile", t.get("detalle") or "Muy buscado esta semana")
            cab = f'<div class="termino">{_h(t["termino"])}</div><div class="det">{_h(det)}</div>'
            if cand:
                prods.append(cand[0])
                slides.append(("mint" if i % 2 == 0 else "cream", cab + _c_producto(cand[0], "")))
            else:
                slides.append(("navy", cab + '<div class="nada">Hoy no encontramos una oferta real.<small>Mejor espera: si baja de verdad, lo publicamos en la web y en Telegram.</small></div>'))
        texto = ("📈 Lo más buscado en Chile esta semana… ¿conviene comprarlo o esperar? Lo revisamos con el historial de precios de 90 días.\n"
                 "Ofertas verificadas: link en el perfil (lapille.cl)")
    slides.append(("pink", _c_cierre()))
    fal = any(_es_fal(o) for o in prods)
    texto += f"\n\n{HASH_TT}" + (f" {HASHTAGS_FAL}" if fal else "")
    return titulo, slides, texto, fal, prods


def tg_grupo(cfg, rutas, caption):
    """Manda hasta 10 imágenes como un solo grupo de archivos (sin perder calidad); el texto va en la última."""
    tok, chat = cfg.get("TELEGRAM_BOT_TOKEN"), tg_chat(cfg)
    if not tok or not chat or not rutas:
        return False
    limite = "----lapille" + str(int(time.time() * 1000))
    media = [{"type": "document", "media": f"attach://f{i}"} for i in range(len(rutas))]
    media[-1]["caption"] = caption[:1000]
    partes = [f'--{limite}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat}\r\n'.encode(),
              f'--{limite}\r\nContent-Disposition: form-data; name="media"\r\n\r\n{json.dumps(media, ensure_ascii=False)}\r\n'.encode()]
    for i, r in enumerate(rutas):
        partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="f{i}"; filename="{os.path.basename(r)}"\r\nContent-Type: image/png\r\n\r\n'.encode()
                      + open(r, "rb").read() + b"\r\n")
    partes.append(f"--{limite}--\r\n".encode())
    st, _, _ = pedir(f"https://api.telegram.org/bot{tok}/sendMediaGroup", {"Content-Type": f"multipart/form-data; boundary={limite}"},
                     b"".join(partes), "POST", 120)
    return st == 200


def armar_video(imagenes, salida, dur=2.6, trans=0.4):
    """Convierte las láminas en un video 9:16 con transición de deslizar (MP4 H.264), sin Claude.
    Usa el ffmpeg que trae el paquete imageio-ffmpeg (bat 11-instalar-video)."""
    if len(imagenes) < 2:
        return None
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        print("Video: falta el paquete imageio-ffmpeg (doble clic en 11-instalar-video.bat). Sigo sin video.")
        return None
    import subprocess
    args, filtros = [ff, "-y", "-loglevel", "error"], []
    for i, img in enumerate(imagenes):
        d = dur + (1.2 if i == len(imagenes) - 1 else 0)
        args += ["-loop", "1", "-t", f"{d:.2f}", "-i", img]
        filtros.append(f"[{i}:v]scale=1080:1920,setsar=1,fps=30,format=yuv420p[a{i}]")
    previo, offset = "a0", 0.0
    for i in range(1, len(imagenes)):
        offset += dur - trans
        filtros.append(f"[{previo}][a{i}]xfade=transition=slideleft:duration={trans}:offset={offset:.2f}[v{i}]")
        previo = f"v{i}"
    args += ["-filter_complex", ";".join(filtros), "-map", f"[{previo}]", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart", salida]
    try:
        subprocess.run(args, check=True, timeout=300)
        print("Video listo:", salida)
        return salida
    except Exception as e:
        print("Video: no pude armarlo:", e)
        return None


def texto_youtube(titulo, texto, prods):
    """Descripción para YouTube Shorts: el texto del carrusel + el link de afiliado de cada producto."""
    lineas = [f"{titulo} · La Pillé", "", texto.split("\n\n")[0], ""]
    for o in prods:
        if o.get("link"):
            lineas.append(f"▸ {o['nombre'][:60]} ({pesos(o['precio'])}): {o['link']}")
    if any(_es_fal(o) for o in prods):
        lineas += ["", HASHTAGS_FAL]
    lineas += ["", "Más ofertas verificadas: https://lapille.cl", "Telegram: https://t.me/lapillecl",
               "Los links son de afiliado: si compras, La Pillé recibe una comisión sin costo extra para ti.",
               "", "#Shorts #ofertas #ofertaschile #descuentos"]
    return "\n".join(lineas)


def tg_archivo(cfg, ruta, caption=""):
    """Manda un archivo (video) a Lucas por Telegram como documento, sin compresión."""
    tok, chat = cfg.get("TELEGRAM_BOT_TOKEN"), tg_chat(cfg)
    if not tok or not chat or not os.path.exists(ruta):
        return False
    limite = "----lapille" + str(int(time.time() * 1000))
    cuerpo = (f'--{limite}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat}\r\n'
              f'--{limite}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n{caption[:1000]}\r\n'
              f'--{limite}\r\nContent-Disposition: form-data; name="document"; filename="{os.path.basename(ruta)}"\r\n'
              f'Content-Type: video/mp4\r\n\r\n').encode() + open(ruta, "rb").read() + f"\r\n--{limite}--\r\n".encode()
    st, _, _ = pedir(f"https://api.telegram.org/bot{tok}/sendDocument", {"Content-Type": f"multipart/form-data; boundary={limite}"},
                     cuerpo, "POST", 180)
    return st == 200


# ---------- Buffer: publica el carrusel en Instagram, TikTok y YouTube sin que Lucas suba nada ----------
# Lucas crea su clave en publish.buffer.com/settings/api y la guarda con: py robot.py --configurar-buffer
# Plan gratis: 3 canales, 600 consultas al día; cada carrusel usa ~15.
BUFFER_API = "https://api.buffer.com"
BUFFER_SUBIDAS = "https://uploads.buffer.com/uploads"
BUFFER_HORA = "21:00"
YOUTUBE_ACTIVO = False        # 20 dic (Lucas): sin YouTube por ahora; todo el foco en TikTok (carrusel + sonido en tendencia)         # hora de publicación del carrusel (si el robot termina después, 20 minutos más tarde)
BUFFER_HORA_REEL = "12:30"    # el Reel de Instagram sale al día siguiente a esta hora (no compite con el carrusel)


def _bf_cab(cfg, extra=None):
    h = {"Authorization": "Bearer " + cfg.get("BUFFER_TOKEN", "")}
    h.update(extra or {})
    return h


def bf_consulta(cfg, consulta, variables=None):
    st, _, txt = pedir(BUFFER_API, _bf_cab(cfg, {"Content-Type": "application/json", "Accept": "application/json"}),
                       json.dumps({"query": consulta, "variables": variables or {}}).encode(), "POST", 60)
    try:
        d = json.loads(txt)
    except Exception:
        d = {}
    if st != 200 or d.get("errors") or "data" not in d:
        msj = (d.get("errors") or [{}])[0].get("message") if d.get("errors") else txt[:200]
        raise RuntimeError(f"Buffer respondió {st}: {msj}")
    return d["data"]


def bf_canales(cfg):
    """Devuelve (organizationId, {"instagram": canal, "tiktok": canal, "youtube": canal})."""
    orgs = bf_consulta(cfg, "query { account { organizations { id name } } }")["account"]["organizations"]
    if not orgs:
        raise RuntimeError("la cuenta de Buffer no tiene organización")
    org = orgs[0]["id"]
    canales = bf_consulta(cfg, "query { channels(input: {organizationId: %s}) { id service name } }" % json.dumps(org))["channels"]
    red = {}
    for c in canales:
        s = str(c.get("service", "")).lower()
        for k in ("instagram", "tiktok", "youtube", "facebook"):
            if k in s and k not in red:
                red[k] = c
    return org, red


def bf_subir(cfg, org, ruta):
    """Sube un archivo local a Buffer (sin hostearlo en ningún lado) y devuelve el id del archivo."""
    datos = open(ruta, "rb").read()
    b = lambda s: base64.b64encode(s.encode()).decode()
    meta = f"filename {b(os.path.basename(ruta))},organizationId {b(org)}"
    st, _, txt = pedir(BUFFER_SUBIDAS, _bf_cab(cfg, {"Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream",
                                                     "Upload-Length": str(len(datos)), "Upload-Metadata": meta}),
                       datos, "POST", 300)
    try:
        a = json.loads(txt)
    except Exception:
        a = {}
    a = a.get("asset") or a.get("data") or a
    if st not in (200, 201) or not a.get("id"):
        raise RuntimeError(f"no pude subir {os.path.basename(ruta)} ({st}: {txt[:150]})")
    return a["id"]


BF_CREAR = ("mutation($input: CreatePostInput!) { createPost(input: $input) { __typename "
            "... on PostActionSuccess { post { id } } ... on MutationError { message } } }")


def bf_publicar(cfg, entrada):
    """createPost con reintentos mientras Buffer procesa el video. Devuelve el id del post."""
    for intento in range(12):
        r = bf_consulta(cfg, BF_CREAR, {"input": entrada})["createPost"]
        if r.get("post"):
            return r["post"]["id"]
        msj = r.get("message") or r.get("__typename") or "error desconocido"
        if re.search(r"process|not ready|pending|upload", msj, re.I) and intento < 11:
            time.sleep(15)
            continue
        raise RuntimeError(msj)


def _hora(base, hhmm):
    h, m = map(int, hhmm.split(":"))
    return base.replace(hour=h, minute=m, second=0, microsecond=0)


def bf_programar(cfg, titulo, texto, texto_yt, imagenes_ig, video, borrador=False, imagenes_tt=None):
    """Programa en Buffer: carrusel de Instagram + video en TikTok y YouTube Shorts (hoy a las 21:00)
    y el Reel de Instagram mañana a las 12:30. Devuelve {red: "ok"/"error ..."} y la hora."""
    ahora = datetime.now()
    hoy = _hora(ahora, BUFFER_HORA)
    if hoy < ahora + timedelta(minutes=20):
        hoy = ahora + timedelta(minutes=20)
    manana = _hora(ahora + timedelta(days=1), BUFFER_HORA_REEL)
    iso = lambda d: d.astimezone().isoformat(timespec="seconds")
    org, red = bf_canales(cfg)
    res = {}
    base = lambda canal, cuando, txt, assets, meta: dict(
        {"channelId": canal["id"], "text": txt, "assets": assets, "schedulingType": "automatic",
         "mode": "customScheduled", "dueAt": iso(cuando), "metadata": meta, "source": "robot-lapille"},
        **({"saveToDraft": True} if borrador else {}))
    id_video = None
    if video and "youtube" in red:  # el video ya solo va a YouTube Shorts (16 dic: sin Reel ni video en TikTok)
        try:
            id_video = bf_subir(cfg, org, video)
        except Exception as e:
            res["youtube"] = f"error: {e}"
    # Instagram: carrusel 4:5 (máximo 10 láminas)
    if "instagram" in red and imagenes_ig:
        try:
            ids = [bf_subir(cfg, org, r) for r in imagenes_ig[:10]]
            assets = [{"image": {"id": i}} for i in ids]
            ultimo = None
            for tipo_ig in ("post",):  # Buffer arma el carrusel solo cuando hay varias imágenes
                try:
                    bf_publicar(cfg, base(red["instagram"], hoy, texto[:2150], assets,
                                          {"instagram": {"type": tipo_ig, "shouldShareToFeed": True}}))
                    ultimo = None
                    break
                except Exception as e:
                    ultimo = e
            if ultimo:
                raise ultimo
            res["instagram"] = "ok"
        except Exception as e:
            res["instagram"] = f"error: {e}"
    # Facebook (27 dic, página facebook.com/lapillecl): el mismo carrusel 4:5 que Instagram
    if "facebook" in red and imagenes_ig:
        try:
            ids_fb = [bf_subir(cfg, org, r) for r in imagenes_ig[:10]]
            bf_publicar(cfg, base(red["facebook"], hoy, texto[:5000], [{"image": {"id": i}} for i in ids_fb],
                                  {"facebook": {"type": "post"}}))
            res["facebook"] = "ok"
        except Exception as e:
            res["facebook"] = f"error: {e}"
    # TikTok (Lucas, 16 dic): carrusel de fotos, no video. Buffer le manda un aviso al celular a la hora y Lucas lo
    # publica desde la app de TikTok eligiendo un sonido en tendencia (por API no se puede poner música).
    if "tiktok" in red and imagenes_tt:
        try:
            ids_tt = [bf_subir(cfg, org, r) for r in imagenes_tt[:35]]
            entrada = base(red["tiktok"], hoy, texto[:2150], [{"image": {"id": i}} for i in ids_tt],
                           {"tiktok": {"title": titulo[:90]}})
            entrada["schedulingType"] = "notification"
            bf_publicar(cfg, entrada)
            res["tiktok"] = "ok"
        except Exception as e:
            res["tiktok"] = f"error: {e}"
    if id_video:
        for k, cuando, txt, meta in (
                ("youtube", hoy, texto_yt[:4900], {"youtube": {"title": (titulo + " · La Pillé")[:100], "categoryId": "26",
                                                               "privacy": "public", "madeForKids": False,
                                                               "notifySubscribers": True, "type": "short"}}),):
            canal = red.get("instagram" if k == "reel" else k)
            if not canal:
                continue
            try:
                bf_publicar(cfg, base(canal, cuando, txt, [{"video": {"id": id_video}}], meta))
                res[k] = "ok"
            except Exception as e:
                res[k] = f"error: {e}"
    for k in ("instagram", "tiktok") + (("youtube",) if YOUTUBE_ACTIVO else ()):
        if k not in red:
            res.setdefault(k, "no está conectado en Buffer")
    return res, hoy, manana


def configurar_buffer():
    import getpass
    ruta = os.path.join(CARPETA, "robot.env")
    actual = leer_env()
    print("Conectar el robot con Buffer.")
    print("1) Entra a https://publish.buffer.com/settings/api y crea una clave (API key).")
    print("2) Cópiala y pégala aquí. No se ve lo que pegas: es normal. Enter vacío = dejar la que ya está.\n")
    v = getpass.getpass("Clave de Buffer: ").strip()
    if v and (len(v) < 20 or " " in v):
        print("  ⚠ Eso no parece una clave de Buffer: no la guardo.")
        v = ""
    actual["BUFFER_TOKEN"] = v or actual.get("BUFFER_TOKEN", "")
    with open(ruta, "w", encoding="utf-8") as f:
        for k, val in actual.items():
            if val:
                f.write(f"{k}={val}\n")
    if not actual.get("BUFFER_TOKEN"):
        print("No hay clave de Buffer guardada.")
        return
    print("\nGuardada en robot.env. Probando...")
    try:
        _, red = bf_canales(leer_env())
        for k in ("instagram", "tiktok", "facebook"):
            print(f"  {k:9}:", ("OK -> " + red[k].get("name", "")) if k in red else "NO está conectado en Buffer")
    except Exception as e:
        print("  Buffer: FALLA ->", e)


def generar_carrusel(ofertas, cfg, tipo=None, enviar=True, borrador=False):
    """Arma el carrusel del día (o el tipo pedido) en formato TikTok e Instagram y se lo manda a Lucas por Telegram."""
    if not NAV or not NAV.ctx:
        return
    tipo = tipo or CARRUSEL_DIA.get(datetime.now().weekday())
    if not tipo:
        return
    armado = armar_carrusel(tipo, ofertas)
    if not armado:
        print(f"Carrusel {tipo}: no hay suficientes ofertas, no se arma.")
        return
    titulo, slides, texto, _, prods = armado
    carpeta = os.path.join(CARPETA, "carruseles", datetime.now().strftime("%Y-%m-%d") + "-" + tipo)
    pg = NAV.ctx.new_page()
    hechas = {}
    try:
        for fmt, (alto, *_r) in FORMATOS.items():
            os.makedirs(os.path.join(carpeta, fmt), exist_ok=True)
            pg.set_viewport_size({"width": 1080, "height": alto})
            hechas[fmt] = []
            for i, (cls, cuerpo) in enumerate(slides, 1):
                pg.set_content(_slide(cls, cuerpo, i, len(slides), fmt), wait_until="networkidle", timeout=60000)
                pg.wait_for_timeout(500)
                ruta = os.path.join(carpeta, fmt, f"{i:02d}.png")
                pg.screenshot(path=ruta, clip={"x": 0, "y": 0, "width": 1080, "height": alto})
                hechas[fmt].append(ruta)
                if fmt == "tiktok":  # TikTok acepta fotos en JPG para los carruseles de fotos
                    jpg = ruta[:-4] + ".jpg"
                    pg.screenshot(path=jpg, type="jpeg", quality=92, clip={"x": 0, "y": 0, "width": 1080, "height": alto})
                    hechas.setdefault("tiktok_jpg", []).append(jpg)
    except Exception as e:
        print("Carrusel: no pude generar las imágenes:", e)
        return
    finally:
        pg.close()
    with open(os.path.join(carpeta, "TEXTO.txt"), "w", encoding="utf-8") as f:
        f.write(texto)
    print(f"Carrusel «{titulo}»: {len(slides)} láminas en {carpeta}")
    video = armar_video(hechas["tiktok"], os.path.join(carpeta, "video-9x16.mp4")) if YOUTUBE_ACTIVO else None
    texto_yt = texto_youtube(titulo, texto, prods)
    with open(os.path.join(carpeta, "TEXTO-YOUTUBE.txt"), "w", encoding="utf-8") as f:
        f.write(texto_yt)
    redes_ok = set()
    marca = os.path.join(carpeta, "programado-en-buffer.txt")
    if enviar and not borrador and os.path.exists(marca):
        # ya se programó hoy (por ejemplo, la corrida de las 20:00 y después el bat 3 o 9): no duplicar publicaciones
        print(f"Carrusel «{titulo}»: ya estaba programado hoy en Buffer; no lo programo de nuevo.")
        return
    if enviar and cfg.get("BUFFER_TOKEN"):
        try:
            res, hoy, manana = bf_programar(cfg, titulo, texto, texto_yt, hechas["instagram"], video, borrador,
                                            imagenes_tt=hechas.get("tiktok_jpg") or hechas["tiktok"])
        except Exception as e:
            res, hoy, manana = {"buffer": f"error: {e}"}, None, None
        nombres = {"facebook": "Facebook (carrusel)", "instagram": "Instagram (carrusel)", "tiktok": "TikTok (carrusel de fotos: te llega un aviso para ponerle sonido y publicar)", "youtube": "YouTube Shorts",
                   "reel": "Instagram Reel", "buffer": "Buffer"}
        lineas = [f"📅 «{titulo}» {'guardado como BORRADOR' if borrador else 'programado'} en Buffer:"]
        for k, v in res.items():
            cuando = ""
            if v == "ok" and hoy:
                cuando = f" · {(manana if k == 'reel' else hoy).strftime('%d-%m %H:%M')}"
            lineas.append(f"{'✅' if v == 'ok' else '⚠'} {nombres.get(k, k)}{cuando}" + ("" if v == "ok" else f" — {v[:160]}"))
            if v == "ok":
                redes_ok.add(k)
        if redes_ok:
            lineas.append("Puedes revisarlo o cambiarlo en buffer.com antes de que salga.")
            if not borrador:
                with open(marca, "w", encoding="utf-8") as f:
                    f.write(", ".join(sorted(redes_ok)) + "\n")
        print("\n".join(lineas))
        tg_avisar(cfg, "\n".join(lineas))
    if enviar and not ({"instagram", "tiktok"} | ({"youtube"} if YOUTUBE_ACTIVO else set())) <= redes_ok:
        # lo que Buffer no pudo publicar, se lo mando a Lucas para que lo suba a mano
        if "tiktok" not in redes_ok:
            tg_grupo(cfg, hechas["tiktok"], f"🎞️ «{titulo}»: carrusel de fotos para TikTok (9:16), ponle un sonido en tendencia. Texto:\n\n" + texto)
        if video and "youtube" not in redes_ok:
            tg_archivo(cfg, video, f"🎬 «{titulo}»: video para YouTube Shorts.")
        if "instagram" not in redes_ok:
            tg_grupo(cfg, hechas["instagram"], "🖼️ Carrusel para el feed de Instagram (4:5), mismo texto")
        if video and "youtube" not in redes_ok:
            tg_avisar(cfg, "▶ Texto para YouTube Shorts (con links):\n\n" + texto_yt[:3500])


# ---------- "Pillé del día" (27 dic): segundo TikTok, al día siguiente a las 13:00 ----------
# Formato según el día en que sale: lunes "¿Adivina el precio?", miércoles "Antes vs. hoy", viernes "Este o este"
# (solo Meli: Creators F no permite comparar ni veredictos negativos), el resto la Pillé normal. Solo TikTok (aviso
# al celular para ponerle sonido en tendencia). No repite un producto en 14 días (pille-dia.json).
PILLE_HORA = "13:00"
PILLE_FORMATO = {0: "adivina", 2: "antes", 4: "esteoeste"}
CATS_CAMI = ("Moda y accesorios", "Calzado", "Niños y juguetes", "Belleza y perfumes")


def _pct_bajo(o):
    hab = o.get("habitual") or 0
    return round((hab - o["precio"]) * 100 / hab) if hab > o["precio"] else 0


def _frase_veredicto(o):
    minimo = o.get("minimo") or 0
    if minimo and o["precio"] <= minimo * 1.03:
        return "Pillé", "Su precio más bajo en 90 días"
    p = _pct_bajo(o)
    if p:
        return ("Pillé" if o.get("veredicto") == "compra" else "Buen precio"), f"{p}% bajo su precio habitual"
    return ("Pillé" if o.get("veredicto") == "compra" else "Buen precio"), "Revisado con 90 días de historial"


def _c_foto_grande(o, texto_abajo):
    return ('<div class="card"><div class="foto"><img src="' + _h(o.get("foto")) + '"></div>'
            '<div class="info"><div class="nombre">' + _h(o["nombre"][:90]) + "</div>" + texto_abajo + "</div></div>")


def _c_veredicto(o, letra=""):
    v, frase = _frase_veredicto(o)
    return ((f'<div class="kick">{_h(letra)}</div>' if letra else '<div class="kick">Nuestro veredicto</div>')
            + f'<h1>{"🔥 " if v == "Pillé" else ""}{_h(v)}</h1><div class="sub">{_h(frase)}.</div>'
            + '<div class="sub" style="margin-top:40px">Hoy: <b>' + pesos(o["precio"]) + "</b>"
            + (" · habitual " + pesos(o["habitual"]) if _pct_bajo(o) else "") + "</div>")


def _c_cierre_pille():
    return ('<h1 style="margin-top:auto">¿Compro o espero? <em>Te lo decimos.</em></h1>'
            '<div class="cta" style="margin-top:60px"><div>Link en el perfil · lapille.cl</div><div>Síguenos: una Pillé nueva cada día</div></div>')


def armar_pille_dia(ofertas, formato, usados):
    """Devuelve (titulo, slides, texto, prods) o None."""
    vig = [o for o in ofertas if (fecha(o.get("vence", "")) or AHORA) > AHORA and o.get("veredicto") in ("compra", "buen-precio")
           and o.get("foto") and o.get("id") not in usados and o.get("precio")]
    if not vig:
        vig = [o for o in ofertas if (fecha(o.get("vence", "")) or AHORA) > AHORA and o.get("veredicto") != "espera"
               and o.get("foto") and o.get("id") not in usados and o.get("precio")]
    orden = lambda o: (o.get("categoria") not in CATS_CAMI, o.get("veredicto") != "compra", -_pct_bajo(o))
    vig.sort(key=orden)
    if formato == "esteoeste":
        mel = [o for o in vig if not _es_fal(o) and _pct_bajo(o) >= 10]
        par = None
        for i, a in enumerate(mel):
            for b in mel[i + 1:]:
                if b.get("categoria") == a.get("categoria") and abs(_pct_bajo(a) - _pct_bajo(b)) >= 3:
                    par = (a, b)
                    break
            if par:
                break
        if not par:
            formato = "normal"
        else:
            a, b = par
            gana = a if _pct_bajo(a) >= _pct_bajo(b) else b
            letra = "A" if gana is a else "B"
            slides = [("navy", '<div class="kick">Este o este</div><h1>¿Cuál <em>conviene</em> más?</h1>'
                               '<div class="sub">Dos ofertas parecidas. Comenta cuál elegirías antes de ver la respuesta 👇</div>'
                               '<div class="desl" style="margin-top:60px">Desliza →</div>'),
                      ("mint", '<div class="kick" style="background:#141B2D">Opción A</div>' + _c_producto(a, "")),
                      ("cream", '<div class="kick" style="background:#141B2D">Opción B</div>' + _c_producto(b, "")),
                      ("navy", f'<div class="kick">Conviene más</div><h1>La opción <em>{letra}</em></h1>'
                               f'<div class="sub">Está {_pct_bajo(gana)}% bajo su precio habitual; la otra, {_pct_bajo(b if gana is a else a)}%. '
                               'Las dos son buenas ofertas, revisadas con 90 días de historial.</div>'),
                      ("pink", _c_cierre_pille())]
            texto = ("🤔 ¿Este o este? Dos ofertas parecidas, una conviene más. Comenta A o B antes de ver la respuesta 👇\n"
                     "Ofertas revisadas cada día: link en el perfil (lapille.cl)\n\n" + HASH_TT)
            return "¿Este o este?", slides, texto, [a, b]
    if formato == "antes":
        cand = [o for o in vig if _pct_bajo(o) >= 15]
        if not cand:
            formato = "normal"
        else:
            o = cand[0]
            ahorro = o["habitual"] - o["precio"]
            slides = [("navy", '<div class="kick">Antes vs. hoy</div><h1>¿Cuánto bajó <em>de verdad?</em></h1>'
                               '<div class="sub">Comparamos con su precio habitual de los últimos 90 días, no con el "antes" de la etiqueta.</div>'
                               '<div class="desl" style="margin-top:60px">Desliza →</div>'),
                      ("cream", _c_foto_grande(o, '<div class="precios"><span class="hab">' + pesos(o["habitual"]) + "</span>"
                                                  '<span class="precio">' + pesos(o["precio"]) + "</span></div>"
                                                  '<div class="ahorro">Ahorras ' + pesos(ahorro) + " (" + str(_pct_bajo(o)) + "%)</div>"
                                                  + ('<div class="hash">' + HASHTAGS_FAL + "</div>" if _es_fal(o) else ""))),
                      ("mint", _c_veredicto(o)),
                      ("pink", _c_cierre_pille())]
            texto = (f"📉 Antes vs. hoy: su precio habitual era {pesos(o['habitual'])} y hoy está a {pesos(o['precio'])}. "
                     "Lo comparamos con 90 días de historial, no con la etiqueta.\n"
                     "¿Lo comprarías? 👇\nLink en el perfil (lapille.cl)\n\n" + HASH_TT + (" " + HASHTAGS_FAL if _es_fal(o) else ""))
            return "Antes vs. hoy", slides, texto, [o]
    if not vig:
        return None
    o = vig[0]
    if formato == "adivina":
        slides = [("navy", _c_foto_grande(o, '<div class="ahorro" style="font-size:44px">¿Cuánto crees que cuesta hoy?</div>'
                                             '<div class="sub">Comenta tu apuesta y desliza 👇</div>')),
                  ("mint", _c_producto(o, "")),
                  ("cream", _c_veredicto(o)),
                  ("pink", _c_cierre_pille())]
        texto = ("🤔 ¿Adivina el precio? Comenta cuánto crees que cuesta hoy y desliza para ver si le achuntaste 👇\n"
                 "Ofertas revisadas cada día: link en el perfil (lapille.cl)\n\n" + HASH_TT + (" " + HASHTAGS_FAL if _es_fal(o) else ""))
        return "¿Adivina el precio?", slides, texto, [o]
    slides = [("navy", '<div class="kick">La Pillé del día</div><h1>¿Este descuento es <em>real?</em></h1>'
                       '<div class="sub">Lo revisamos con 90 días de historial de precios.</div><div class="desl" style="margin-top:60px">Desliza →</div>'),
              ("mint", _c_producto(o, "")),
              ("cream", _c_veredicto(o)),
              ("pink", _c_cierre_pille())]
    v, frase = _frase_veredicto(o)
    texto = (f"🔥 La Pillé del día: {frase.lower()}. ¿Te lo llevarías? 👇\n"
             "Ofertas revisadas cada día: link en el perfil (lapille.cl)\n\n" + HASH_TT + (" " + HASHTAGS_FAL if _es_fal(o) else ""))
    return "La Pillé del día", slides, texto, [o]


def generar_pille_dia(ofertas, cfg, formato=None, enviar=True):
    """Arma la "Pillé del día" (TikTok 9:16) y la programa en Buffer para mañana a las 13:00 (aviso al celular)."""
    if not NAV or not NAV.ctx:
        return
    manana = datetime.now() + timedelta(days=1)
    formato = formato or PILLE_FORMATO.get(manana.weekday(), "normal")
    reg_ruta = os.path.join(CARPETA, "pille-dia.json")
    registro = leer_json_local("pille-dia.json", {})
    limite = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
    usados = {k for k, v in registro.items() if v >= limite}
    armado = armar_pille_dia(ofertas, formato, usados)
    if not armado:
        print("Pillé del día: no hay ofertas para armarla.")
        return
    titulo, slides, texto, prods = armado
    carpeta = os.path.join(CARPETA, "carruseles", manana.strftime("%Y-%m-%d") + "-pille-dia")
    marca = os.path.join(carpeta, "programado-en-buffer.txt")
    if enviar and os.path.exists(marca):
        print("Pillé del día: ya estaba programada para mañana; no la programo de nuevo.")
        return
    os.makedirs(carpeta, exist_ok=True)
    alto = FORMATOS["tiktok"][0]
    pg = NAV.ctx.new_page()
    rutas = []
    try:
        pg.set_viewport_size({"width": 1080, "height": alto})
        for i, (cls, cuerpo) in enumerate(slides, 1):
            pg.set_content(_slide(cls, cuerpo, i, len(slides), "tiktok"), wait_until="networkidle", timeout=60000)
            pg.wait_for_timeout(500)
            jpg = os.path.join(carpeta, f"{i:02d}.jpg")
            pg.screenshot(path=jpg, type="jpeg", quality=92, clip={"x": 0, "y": 0, "width": 1080, "height": alto})
            rutas.append(jpg)
    except Exception as e:
        print("Pillé del día: no pude generar las imágenes:", e)
        return
    finally:
        pg.close()
    with open(os.path.join(carpeta, "TEXTO.txt"), "w", encoding="utf-8") as f:
        f.write(texto)
    print(f"Pillé del día «{titulo}»: {len(slides)} láminas en {carpeta}")
    if not enviar or not cfg.get("BUFFER_TOKEN"):
        return
    try:
        org, red = bf_canales(cfg)
        if "tiktok" not in red:
            raise RuntimeError("TikTok no está conectado en Buffer")
        ids = [bf_subir(cfg, org, r) for r in rutas]
        cuando = _hora(manana, PILLE_HORA)
        bf_publicar(cfg, {"channelId": red["tiktok"]["id"], "text": texto[:2150], "assets": [{"image": {"id": i}} for i in ids],
                          "schedulingType": "notification", "mode": "customScheduled",
                          "dueAt": cuando.astimezone().isoformat(timespec="seconds"),
                          "metadata": {"tiktok": {"title": titulo[:90]}}, "source": "robot-lapille"})
        with open(marca, "w", encoding="utf-8") as f:
            f.write("tiktok\n")
        for o in prods:
            registro[o["id"]] = datetime.now().strftime("%Y-%m-%d")
        with open(reg_ruta, "w", encoding="utf-8") as f:
            json.dump(registro, f)
        aviso = f"📅 «{titulo}» programada en TikTok para mañana {cuando.strftime('%d-%m %H:%M')} (te llega un aviso para ponerle sonido y publicar)."
    except Exception as e:
        aviso = f"⚠ «{titulo}» no se pudo programar en Buffer ({str(e)[:150]}). Te mando las fotos para subirla a mano."
        tg_grupo(cfg, rutas, f"🎞️ «{titulo}»: carrusel de fotos para TikTok, ponle un sonido en tendencia. Texto:\n\n" + texto)
    print(aviso)
    tg_avisar(cfg, aviso)


# =====================================================================
# Parte 2 y 3: buscar ofertas nuevas en Knasta, revisar stock y generar links en Creators F
# =====================================================================
META_VIGENTES = 300   # tope de esta corrida; sube sola con el piso (ver ajustar_piso)
PISO_VIGENTES = 200   # piso mínimo; sube solo con lo logrado (ver ajustar_piso)
PISO_BASE, META_BASE, META_MAX = 200, 300, 500


def ajustar_piso():
    """Trinquete (Lucas, 15 dic): lo que se gana no se pierde. El piso es el 90% del máximo de vigentes de los
    últimos 7 días (nunca menos de 200) y la meta queda 100 por encima del piso (entre 300 y 500)."""
    global PISO_VIGENTES, META_VIGENTES
    hist = leer_json_local("vigentes.json", {})
    hace7 = (AHORA - timedelta(days=7)).strftime("%Y-%m-%d")
    maximo = max([n for d, n in hist.items() if d >= hace7] or [0])
    PISO_VIGENTES = max(PISO_BASE, int(maximo * 0.9))
    META_VIGENTES = min(META_MAX, max(META_BASE, PISO_VIGENTES + 100))


def anotar_vigentes(n):
    hist = leer_json_local("vigentes.json", {})
    hoy = AHORA.strftime("%Y-%m-%d")
    hist[hoy] = max(n, hist.get(hoy, 0))
    hist = dict(sorted(hist.items())[-60:])
    with open(os.path.join(CARPETA, "vigentes.json"), "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=1)


def leer_json_local(nombre, defecto):
    try:
        with open(os.path.join(CARPETA, nombre), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return defecto
MAX_NUEVAS = 80
# Comisión aproximada (%) por tienda y categoría (Creators F y panel de afiliados de Mercado Libre de Lucas).
# A calidad parecida gana la de mayor comisión; la comisión nunca cambia un veredicto.
COMISION = {
    "falabella": {"Moda y accesorios": 15, "Calzado": 15, "Deporte y aire libre": 15, "Niños y juguetes": 15,
                  "Belleza y perfumes": 10, "Hogar y cocina": 9, "Tecnología y gamer": 5},
    "mercadolibre": {"Moda y accesorios": 16, "Calzado": 16, "Deporte y aire libre": 11, "Niños y juguetes": 11,
                     "Belleza y perfumes": 11, "Hogar y cocina": 11, "Tecnología y gamer": 7},
}
# Mezcla de tiendas (Lucas, 15 dic): Mercado Libre mayoría (~60% de lo vigente), sin perder el margen de Falabella.
# Falabella se queda donde paga 15% (moda, calzado, niños, deporte); en hogar, belleza y tecnología Meli paga más y va primero.
FAL_15 = {"Moda y accesorios", "Calzado", "Niños y juguetes", "Deporte y aire libre"}
MAX_FAL_VIGENTES = 0.40     # sobre el piso, Falabella no suma más en hogar/belleza/tecnología si ya es >40% de lo vigente
TOPE_FAL_CORRIDA = 0.60     # sobre el piso, Falabella se lleva como máximo el 60% de las nuevas de una corrida
PREFERENCIA_MELI = 3        # puntos extra a Meli al ordenar, fuera de las categorías donde Falabella paga 15%
# Meta 250 con 7 categorías (Lucas, 13 dic): ~60% en categorías de 15-16%, Tecnología y gamer ~11% (comisión baja)
# y Hogar con espacio para muebles. La categoría final la pone scripts/categorias.py en la Mantención del sitio.
OBJETIVO_CAT = {"Moda y accesorios": 45, "Calzado": 45, "Niños y juguetes": 48, "Belleza y perfumes": 38,
                "Hogar y cocina": 52, "Deporte y aire libre": 36, "Tecnología y gamer": 36}
# Muebles (dentro de Hogar): Meli paga 11% y Falabella 10% si es marketplace 4-5 estrellas o deco; IKEA solo 5% -> fuera.
MUEBLE = re.compile(r"\b(escritorio|silla de escritorio|silla ergon[oó]mica|velador|rack|mesa de centro|mesa plegable|estante|"
                    r"estanter[ií]a|zapatero|c[oó]moda|cl[oó]set|sill[oó]n|puff|espejo de pie|mueble|fut[oó]n|repisa)\b", re.I)
MAX_MUEBLES = 15   # tope de muebles vigentes: nutren Hogar sin desplazar categorías que pagan más
EXCLUIR = re.compile(r"pistola tra|réplica|replica|umarex|shilajit|reacondicionad|usado|al azar|surtido|aleatori|"
                     r"repuesto|rodamiento|bater[ií]a (para |de )?(notebook|laptop)|cartucho|t[oó]ner|recambio|toallas h[uú]medas|"
                     r"pa[ñn]ales|\bcable\b|\bfunda\b|carcasa|\bmica\b|adaptador", re.I)
JUEGO_VIEJO = re.compile(r"\b(?:nba 2k|2k|fifa|fc|madden|pes)\s?(\d{2})\b", re.I)  # juegos de hace años: sin valor
CREATORS = "https://creators.falabella.com/publisher/campaign/16240/deeplink_generator"


def gh_json(ruta):
    st, _, txt = pedir(f"https://api.github.com/repos/{REPO}/contents/{ruta}", {"Accept": "application/vnd.github.raw"})
    try:
        return json.loads(txt) if st == 200 else {}
    except Exception:
        return {}


def mediana(xs):
    s = sorted(xs)
    n = len(s)
    return (s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2) if n else None


def knasta_json(ruta):
    st, _, html = NAV.pedir("https://knasta.cl", ruta)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html or "", re.S)
    if st != 200 or not m:
        return None
    try:
        return json.loads(m.group(1)).get("props", {}).get("pageProps", {}).get("initialData") or {}
    except Exception:
        return None


def analizar_knasta(item):
    """Misma lógica que herramientas/knasta-lote.js: habitual = mediana 90 días; mínimo previo antes del precio actual."""
    tienda = item.get("retail") or "falabella"
    d = knasta_json(f"/detail/{tienda}/{item['product_id']}/{item.get('seo_title') or 'x'}")
    p = (d or {}).get("product")
    if not p:
        return None
    crudo = p.get("dprices") or p.get("prices") or []
    if p.get("current_price") is None or (crudo and isinstance(crudo[-1], dict) and crudo[-1].get("price") is None):
        return None  # sin stock según Knasta
    serie = [num(x.get("price") if isinstance(x, dict) else x) for x in crudo]
    serie = [x for x in serie if x][-90:]
    hoy = num(p.get("current_price")) or (serie[-1] if serie else None)
    if not serie or not hoy:
        return None
    i = len(serie)
    while i > 0 and abs(serie[i - 1] - hoy) <= hoy * 0.005:
        i -= 1
    antes = serie[:i]
    habitual = round(mediana(serie))
    r = {"hoy": hoy, "habitual": habitual, "minimoPrevio": min(antes) if antes else None, "dias": len(serie),
         "rating": p.get("rating_average"), "opiniones": p.get("rating_total") or 0,
         "foto": p.get("image") if isinstance(p.get("image"), str) else item.get("image", ""),
         "nombre": p.get("title") or item.get("title", ""), "marca": p.get("brand") or item.get("brand", ""),
         "tienda": tienda, "url": link_limpio(next((p.get(k) for k in ("url", "link", "product_url", "retail_url") if p.get(k)), "")
                                          or item.get("url") or "")}
    r["ahorroPct"] = round((habitual - hoy) / habitual * 100, 1) if habitual else 0
    umbral = 15 if hoy > 100000 else 20
    if r["dias"] < 30 or r["minimoPrevio"] is None or hoy < 5000:
        r["veredicto"] = "descartar"
    elif hoy <= r["minimoPrevio"] * 1.03 and r["ahorroPct"] >= umbral:
        r["veredicto"] = "compra"
    elif r["ahorroPct"] >= 10:
        r["veredicto"] = "buen-precio"
    elif r["ahorroPct"] < 5 and r["minimoPrevio"] <= hoy * 0.88:
        # hoy está en su precio de siempre, pero hace poco estuvo bastante más barato: conviene esperar
        r["veredicto"] = "espera"
        r["objetivo"] = precio_objetivo(r["minimoPrevio"], hoy)
    else:
        r["veredicto"] = "descartar"
    return r


def reveredicto(r, precio):
    """Recalcula el veredicto con el precio real de la tienda. Si sigue siendo oferta, actualiza r y devuelve True."""
    hab, mp = r.get("habitual") or 0, r.get("minimoPrevio") or 0
    if not hab or not precio:
        return False
    ahorro = (hab - precio) / hab * 100
    if precio <= mp * 1.03 and ahorro >= (15 if precio > 100000 else 20):
        ver = "compra"
    elif ahorro >= 10:
        ver = "buen-precio"
    else:
        return False
    r.update({"hoy": precio, "ahorroPct": round(ahorro, 1), "veredicto": ver})
    return True


def precio_objetivo(minimo, hoy):
    """Precio al que vale la pena comprar: cerca de su mínimo de 90 días, redondeado a $X.990."""
    x = min(minimo * 1.05, hoy * 0.9)
    paso = 1000 if x >= 20000 else 100
    return max(int(minimo), int(round(x / paso)) * paso - 10)


def link_limpio(u):
    """URL de la tienda sin parámetros. Nunca usa el link de afiliado de Knasta."""
    try:
        x = urllib.parse.urlparse(urllib.parse.urljoin("https://knasta.cl", u))
        real = urllib.parse.parse_qs(x.query).get("partner_url")
        if real:
            x = urllib.parse.urlparse(real[0])
        if not x.hostname or x.hostname.endswith("knasta.cl") or x.hostname.endswith("creators.falabella.com"):
            return ""
        return f"https://{x.hostname}{x.path}"
    except Exception:
        return ""


def limpiar_nombre(t, marca):
    t = re.sub(r"\s+", " ", t or "").strip()
    for _ in range(3):
        t = re.sub(r"\s+(XXS|XS|S|M|L|XL|XXL|XXXL|\d{1,2}(\.5)?( CL)?|\d+/\d+|Talla \S+)$", "", t, flags=re.I)
    t = re.sub(r"[\s:;,\-–|]+$", "", t)
    if marca and marca.lower() not in t.lower() and not re.match(r"gen[eé]ric", marca, re.I):
        t = f"{t} {marca}"
    return t[:90]


COLORES = set("negro negra blanco blanca azul rojo roja gris rosado rosada rosa verde beige cafe oscuro oscura claro clara amarillo amarilla "
               "morado morada celeste plateado plateada dorado dorada multicolor naranja burdeo calipso lila marino".split())
RELLENO = set("de del la el los las para con y en 1 unidad un una pack set mujer hombre unisex".split())


def palabras_clave(nombre):
    t = nombre.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ñ", "n")):
        t = t.replace(a, b)
    t = re.sub(r"\bga\s*ma\b", "gama", t)
    ws = {w for w in re.findall(r"[a-z0-9]+", t) if len(w) > 1 and w not in COLORES and w not in RELLENO}
    return frozenset(ws)


UNIDAD = re.compile(r"^\d+(ml|cc|cm|mm|m|gb|tb|mb|w|v|mah|hz|kg|g|gr|l|lt|lts|oz|pcs|pzs|mp|p|k|x\d+)$")
NO_MODELO = {"ps3", "ps4", "ps5", "en1", "2en1", "3en1", "4en1", "usb2", "usb3", "wifi6", "bt5", "tws", "nfc"}  # plataformas y genéricos


def clave_modelo(nombre):
    """(tipo de producto, modelo) para reconocer el mismo producto publicado por distintos vendedores:
    primera palabra útil + códigos de modelo con letras y números (go5, wh1000xm5), sin medidas como 500ml o 5v."""
    t = nombre.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ñ", "n")):
        t = t.replace(a, b)
    t = re.sub(r"\b([a-z]{1,4})\s+(\d{1,4})\b", r"\1\2", t)  # "go 5" -> "go5", "pro 3" -> "pro3"
    ws = [w for w in re.findall(r"[a-z0-9]+", t) if len(w) > 1 and w not in COLORES and w not in RELLENO]
    tipo = ws[0] if ws else ""
    modelos = frozenset(w for w in ws if re.search(r"[a-z]", w) and re.search(r"\d", w) and len(w) >= 3
                        and not UNIDAD.match(w) and w not in NO_MODELO and w != tipo)
    return (tipo, modelos)


def es_duplicado(nombre, vistos, modelos=None):
    """Mismo producto: mismas palabras sin colores ni relleno (3+ palabras), o mismo tipo y mismo código de modelo."""
    k = palabras_clave(nombre)
    if len(k) >= 3 and k in vistos:
        return True
    if modelos is not None:
        tipo, mods = clave_modelo(nombre)
        return bool(mods) and any(t == tipo and (mods & m) for t, m in modelos)
    return False


def slug(t):
    t = t.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ñ", "n")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40]


def elegir_busquedas(quedan, maximo=18, tendencias=()):
    dem = gh_json("herramientas/demanda.json")
    med = gh_json("herramientas/medicion-semanal.json")
    vig = [o for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA]
    falta = {c: OBJETIVO_CAT[c] - sum(1 for o in vig if o.get("categoria") == c) for c in OBJETIVO_CAT}
    qs = []
    for b in (med.get("busquedasSinResultado") or [])[:5]:
        q = b.get("q") if isinstance(b, dict) else b
        if q:
            qs.append((str(q), None))
    for q in list(tendencias)[:8]:  # lo que más se busca en Mercado Libre esta semana
        if q.lower() not in {x.lower() for x, _ in qs}:
            qs.append((q, None))
    # Segmentos «¿Para quién es?» (herramientas/segmentos.json, 21 dic): si uno tiene menos de su meta de ofertas
    # vigentes, sus búsquedas van primero (hasta 6 por corrida), para que las tarjetas de la portada no queden vacías.
    md = (AHORA - timedelta(hours=3)).strftime("%m-%d")
    def en_temporada(sg):
        t = sg.get("temporada") or {}
        d, h = t.get("desde", "01-01"), t.get("hasta", "12-31")
        return d <= md <= h if d <= h else (md >= d or md <= h)
    segs = [sg for sg in (gh_json("herramientas/segmentos.json") or {}).get("segmentos", []) if en_temporada(sg)]
    falta_seg = {sg["nombre"]: sg.get("meta", 12) - sum(1 for o in vig if sg["nombre"] in (o.get("colecciones") or []) and o.get("veredicto") != "espera")
                 for sg in segs}
    cola, n_seg = [], 0
    for sg in sorted(segs, key=lambda sg: -falta_seg[sg["nombre"]]):
        if falta_seg[sg["nombre"]] > 0:
            bs = list(sg.get("busquedas") or [])
            random.shuffle(bs)
            cola.append(bs[:3 if falta_seg[sg["nombre"]] >= 6 else 2])
    while cola and n_seg < 6:
        for bs in list(cola):
            if not bs:
                cola.remove(bs)
            elif n_seg < 6:
                b = bs.pop(0)
                if b["q"].lower() not in {x.lower() for x, _ in qs}:
                    qs.append((b["q"], b.get("categoria")))
                    n_seg += 1
    if any(v > 0 for v in falta_seg.values()):
        print("Segmentos bajo su meta: " + ", ".join(f"{k} ({v})" for k, v in falta_seg.items() if v > 0))
    busq = [b for b in dem.get("busquedas", []) if b.get("prioridad") in ("A", "B")]
    busq += (gh_json("herramientas/busquedas-robot.json") or {}).get("busquedas", [])
    # Reparto por turnos entre las categorías que faltan, proporcional a lo que le falta a cada una;
    # dentro de cada categoría, orden al azar (cada corrida prueba otras búsquedas).
    grupos, vistas = {}, {q.lower() for q, _ in qs}
    for x in busq:
        c = x.get("categoria")
        if falta.get(c, 0) > 0 and x["q"].lower() not in vistas:
            vistas.add(x["q"].lower())
            grupos.setdefault(c, []).append(x["q"])
    # 22 dic: rotación con memoria. Las búsquedas usadas en las últimas corridas quedan al final de la fila
    # (Knasta devuelve casi lo mismo si se repite la búsqueda al día siguiente: muchos "repetido").
    usadas_antes = leer_json_local("busquedas-usadas.json", {})
    for g in grupos.values():
        random.shuffle(g)
        g.sort(key=lambda q: usadas_antes.get(q.lower(), ""), reverse=True)  # .pop() saca primero las nunca usadas / más antiguas
    usadas = {c: 0 for c in grupos}
    while len(qs) < maximo and any(grupos.values()):
        c = max((c for c in grupos if grupos[c]), key=lambda c: falta[c] / (usadas[c] + 1))
        qs.append((grupos[c].pop(), c))
        usadas[c] += 1
    try:
        hoy = AHORA.strftime("%Y-%m-%d")
        for q, _ in qs:
            usadas_antes[q.lower()] = hoy
        limite = (AHORA - timedelta(days=30)).strftime("%Y-%m-%d")
        usadas_antes = {k: v for k, v in usadas_antes.items() if v >= limite}
        with open(os.path.join(CARPETA, "busquedas-usadas.json"), "w", encoding="utf-8") as f:
            json.dump(usadas_antes, f, ensure_ascii=False, indent=0)
    except Exception:
        pass
    return qs, falta


# Categorías de Mercado Libre Chile -> nuestras categorías (la final la ajusta scripts/categorias.py según el producto)
MELI_CATS = [("MLC1430", "Moda y accesorios"), ("MLC1430", "Calzado"), ("MLC1574", "Hogar y cocina"), ("MLC5726", "Hogar y cocina"),
             ("MLC1276", "Deporte y aire libre"), ("MLC1132", "Niños y juguetes"), ("MLC1246", "Belleza y perfumes"),
             ("MLC1000", "Tecnología y gamer")]
RE_CALZADO = re.compile(r"zapatill|zapato|bot[ií]n|botas?\b|sandalia|chala|pantufla|crocs", re.I)


def ofertas_meli(falta, paginas=2):
    """Lee las páginas de ofertas de Mercado Libre de las categorías que faltan. Devuelve candidatas con forma de Knasta."""
    if not NAV or not NAV.ctx:
        return []
    out, hechas = [], set()
    pg = NAV.ctx.new_page()
    for codigo, cat in MELI_CATS:
        if falta.get(cat, 0) <= 0 or (codigo, cat) in hechas:
            continue
        hechas.add((codigo, cat))
        for n in range(1, (paginas + 2 if cat in ("Moda y accesorios", "Calzado") else paginas) + 1):
            try:
                pg.goto(f"https://www.mercadolibre.cl/ofertas?category={codigo}" + (f"&page={n}" if n > 1 else ""),
                        wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(3000)
                if "account-verification" in pg.url or "/login" in pg.url:
                    print("Mercado Libre pidió verificación: sin sesión en el navegador del robot (7-iniciar-sesion-meli.bat).")
                    pg.close()
                    return out
                tarjetas = pg.evaluate(r"""() => [...document.querySelectorAll('[class*="poly-card"]')].map(c => {
                    const a = c.querySelector('a[href*="mercadolibre.cl"]'); if (!a) return null;
                    const u = a.href.split('?')[0].split('#')[0];
                    const m = u.match(/\/p\/(MLC\d+)|\/up\/(MLCU\d+)|(MLC-\d+)/); if (!m) return null;
                    const t = c.innerText; const pc = t.match(/(\d+)% OFF/);
                    const precios = [...c.querySelectorAll('.andes-money-amount__fraction')].map(e => +e.innerText.replace(/\D/g, ''));
                    return {id: m[1] || m[2] || m[3], url: u, titulo: (a.innerText || a.title || '').trim(), pct: pc ? +pc[1] : 0,
                            precio: precios.length > 1 ? precios[1] : precios[0] || 0};
                }).filter(Boolean)""")
            except Exception as e:
                print(f"  ofertas Meli {codigo}: {e}")
                break
            for t in tarjetas:
                es_calzado = bool(RE_CALZADO.search(t["titulo"]))
                if codigo == "MLC1430" and es_calzado != (cat == "Calzado"):
                    continue
                if not (5000 <= (t["precio"] or 0) <= 250000) or t["pct"] < 15:
                    continue
                out.append({"product_id": t["id"], "retail": "mercadolibre", "title": t["titulo"], "current_price": t["precio"],
                            "percent": -t["pct"], "url": t["url"], "seo_title": "x", "_q": f"ofertas Meli {codigo}", "_cat": cat})
            time.sleep(1.0)
    try:
        pg.close()
    except Exception:
        pass
    print(f"  {len(out)} candidatas desde las ofertas de Mercado Libre")
    return out


def buscar_nuevas(quedan, tendencias=(), sin_falabella=False):
    vig = sum(1 for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA)
    cupo = min(MAX_NUEVAS, META_VIGENTES - vig)
    if cupo <= 0:
        return [], [], f"Ya hay {vig} vigentes (meta {META_VIGENTES}): no busqué nuevas.", []
    # lo ya publicado, por el código de Knasta (la URL de la tienda puede traer el código de la variante, que es otro)
    ya = {sku_falabella(o) for o in quedan} | {m.group(1) for o in quedan for m in [re.search(r"/detail/[a-z]+/([^/]+)", o.get("knasta", ""))] if m}
    reponer = vig < META_VIGENTES - 30  # modo reposición: mientras falten más de 30 para la meta, busca más fuerte
    qs, falta = elegir_busquedas(quedan, 40 if reponer else 20, tendencias)
    print(f"\nBuscando nuevas (faltan {cupo} para {META_VIGENTES}) en {len(qs)} búsquedas de Knasta...")
    cand, vistos = [], set()
    for q, cat in qs:
      # dos pasadas por búsqueda: mezcla de ambas tiendas y solo Mercado Libre (si no, Falabella tapa a Meli en Knasta)
      pasadas = [("falabella%2Cmercadolibre", 1), ("mercadolibre", 1)] + ([("falabella%2Cmercadolibre", 2)] if reponer else [])
      for socios, pagina in pasadas:
        d = knasta_json("/results?q=" + urllib.parse.quote(q) + "&partners=" + socios + (f"&page={pagina}" if pagina > 1 else ""))
        time.sleep(1.0)
        for it in (d or {}).get("products") or []:
            pid = str(it.get("product_id"))
            if it.get("retail") not in ("falabella", "mercadolibre") or pid in ya or pid in vistos:
                continue
            precio = it.get("current_price") or 0
            if not (5000 <= precio <= 250000) or not ((it.get("percent") or 0) <= -15 or it.get("is_best_price")):
                continue
            if EXCLUIR.search(it.get("title") or ""):
                continue
            jv = JUEGO_VIEJO.search(it.get("title") or "")
            if jv and int(jv.group(1)) < AHORA.year % 100 - 1:
                continue
            vistos.add(pid)
            cand.append(dict(it, _q=q, _cat=cat))
    # Fuente directa de Mercado Libre: sus páginas de ofertas por categoría (con la sesión de Lucas);
    # el historial lo sigue dando Knasta por el código del producto.
    for it in ofertas_meli(falta):
        pid = it["product_id"]
        if pid not in ya and pid not in vistos and not EXCLUIR.search(it["title"]):
            vistos.add(pid)
            cand.append(it)
    cand.sort(key=lambda x: ((x.get("percent") or 0), -(x.get("rating_total") or 0)))
    tope = 800 if vig < PISO_VIGENTES else (500 if reponer else 250)
    if sin_falabella:  # sesión de Creators F cerrada: todo el análisis para Mercado Libre
        cand = [c for c in cand if c.get("retail") == "mercadolibre"][:tope]
    else:
        # 22 dic: las de las páginas de ofertas de Meli casi nunca tienen historial en Knasta (350 de 350 sin historial);
        # primero van las de Meli que salieron de la búsqueda en Knasta (esas sí traen historial)
        meli = sorted([c for c in cand if c.get("retail") == "mercadolibre"], key=lambda c: 0 if c.get("_q") else 1)[:int(tope * 0.7)]  # Meli se lleva hasta el 70% del análisis
        cand = meli + [c for c in cand if c.get("retail") != "mercadolibre"][:tope - len(meli)]
    print(f"{len(cand)} candidatas a analizar ({sum(1 for c in cand if c.get('retail') == 'mercadolibre')} de Mercado Libre)"
          + (" · solo Mercado Libre porque la sesión de Creators F está cerrada" if sin_falabella else "") + "...")
    finalistas = []
    esperas, analizados = [], []
    sin_hist = {"falabella": 0, "mercadolibre": 0}
    rescatadas = 0
    for it in cand:
        r = analizar_knasta(it)
        time.sleep(1.2)
        if not r and it.get("retail") == "mercadolibre" and str(it.get("_q", "")).startswith("ofertas Meli"):
            # Knasta no lo tiene por el código de la publicación: lo busco por nombre
            alt = knasta_por_nombre(it)
            if alt:
                r = analizar_knasta(alt)
                time.sleep(1.2)
                if r:
                    rescatadas += 1
                    it = dict(it, product_id=alt["product_id"], seo_title=alt.get("seo_title") or "x")
        if not r:
            sin_hist[it.get("retail") or "falabella"] = sin_hist.get(it.get("retail") or "falabella", 0) + 1
        if r:
            analizados.append((it, r))
            guardar_precio_meli(it, r)
        if not r or r["veredicto"] == "descartar":
            continue
        if r["opiniones"] and (r["rating"] or 0) < 4.0:
            continue
        if r["opiniones"] < 3 and r["dias"] < 60:
            continue
        if r["veredicto"] == "espera":
            # solo Mercado Libre (Creators F no permite veredictos negativos) y productos con opiniones (buscados)
            if r.get("tienda") == "mercadolibre" and r["opiniones"] >= 3 and "mercadolibre" in r.get("url", ""):
                esperas.append((it, r))
            continue
        finalistas.append((it, r))
    guardar_analizados(analizados)
    DIAG["historial"] = (f"Sin historial en Knasta: Falabella {sin_hist.get('falabella', 0)}, Meli {sin_hist.get('mercadolibre', 0)}"
                         f" · Meli rescatadas buscando por nombre: {rescatadas}")
    print(DIAG["historial"])
    def comision(x):
        if MUEBLE.search(x[1].get("nombre") or ""):
            return 11 if x[1].get("tienda") == "mercadolibre" else 10
        return COMISION.get(x[1].get("tienda"), {}).get(x[0]["_cat"] or "Hogar y cocina", 8)
    muebles = sum(1 for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA and MUEBLE.search(o.get("nombre", "")))
    def preferencia(x):
        cat_x = x[0]["_cat"] or "Hogar y cocina"
        return PREFERENCIA_MELI if x[1].get("tienda") == "mercadolibre" and cat_x not in FAL_15 else 0
    finalistas.sort(key=lambda x: (x[1]["veredicto"] != "compra", -(x[1]["ahorroPct"] + comision(x) + preferencia(x))))
    tiendas = {x[1].get("tienda") for x in finalistas}
    bajo_piso = vig < PISO_VIGENTES
    tope_fal = cupo if (bajo_piso or sin_falabella or len(tiendas) < 2) else max(1, round(cupo * TOPE_FAL_CORRIDA))
    vig_of = [o for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA and o.get("veredicto") != "espera"]
    fal_vig = sum(1 for o in vig_of if _es_fal(o))
    por_tienda = {}
    print(f"{len(finalistas)} pasan el historial; reviso stock en la tienda...")
    elegidas, para_revisar, por_cat = [], [], {}
    nombres = [palabras_clave(o.get("nombre", "")) for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA]
    modelos = [clave_modelo(o.get("nombre", "")) for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA]
    motivos = {}

    def descarte(tienda, motivo):
        k = f"{'Meli' if tienda == 'mercadolibre' else 'Falabella'}: {motivo}"
        motivos[k] = motivos.get(k, 0) + 1
    for it, r in finalistas:
        if len(elegidas) >= cupo:
            break
        cat = it["_cat"] or "Hogar y cocina"  # sin categoría (tendencias, sin resultado): la ajusta la Mantención
        tienda = r.get("tienda")
        es_mueble = bool(MUEBLE.search(r.get("nombre") or ""))
        if es_mueble and "ikea" in f'{r.get("nombre", "")} {r.get("marca", "")}'.lower():
            descarte(tienda, "mueble IKEA (comisión 5%)")
            continue
        if es_mueble and muebles >= MAX_MUEBLES:
            descarte(tienda, "muebles al tope")
            continue
        if it["_cat"] and por_cat.get(cat, 0) >= max(falta.get(cat, 0), 0) + (12 if vig < PISO_VIGENTES else 4):
            descarte(tienda, f"categoría llena ({cat})")
            continue
        if tienda != "mercadolibre":
            if por_tienda.get(tienda, 0) >= tope_fal:
                descarte(tienda, "tope por tienda (Meli va primero)")
                continue
            total = len(vig_of) + len(elegidas)
            if (not bajo_piso and cat not in FAL_15 and total
                    and (fal_vig + por_tienda.get(tienda, 0)) / total > MAX_FAL_VIGENTES):
                descarte(tienda, "Meli paga más en esta categoría")
                continue
        nombre = limpiar_nombre(r["nombre"], r["marca"])
        if es_duplicado(nombre, nombres, modelos):
            descarte(tienda, "repetido")
            continue
        sku = str(it["product_id"])
        if r["tienda"] == "mercadolibre":
            if "mercadolibre" not in r["url"]:
                descarte(tienda, "sin URL de la tienda")
                continue
            st = revisar_mercadolibre(r["url"])
        else:
            st = revisar_falabella(sku)
        time.sleep(PAUSA)
        if st["estado"] != "ok":
            descarte(tienda, "sin stock o no disponible")
            continue
        a, b = (st.get("variantes") or "1/1").split("/")
        if int(b) >= 4 and int(a) / int(b) < 0.40:
            descarte(tienda, "pocas tallas")
            para_revisar.append(f"{nombre[:45]}: pocas tallas ({a} de {b})")
            continue
        if abs(st["precio"] - r["hoy"]) > r["hoy"] * 0.01 and reveredicto(r, st["precio"]):
            pass  # el precio cambió, pero con el precio real de la tienda sigue siendo oferta: entra con ese precio
        elif abs(st["precio"] - r["hoy"]) > r["hoy"] * 0.01:
            descarte(tienda, "precio distinto en la tienda")
            para_revisar.append(f"{nombre[:45]}: precio tienda {pesos(st['precio'])} ≠ Knasta {pesos(r['hoy'])}")
            continue
        if st.get("extra"):
            r["extra"] = st["extra"]
        if st.get("pagos"):
            r["pagos"] = st["pagos"]
        if st.get("url") and r.get("tienda") != "mercadolibre":
            r["url"] = st["url"]
        nombres.append(palabras_clave(nombre))
        modelos.append(clave_modelo(nombre))
        muebles += es_mueble
        por_cat[cat] = por_cat.get(cat, 0) + 1
        por_tienda[r.get("tienda")] = por_tienda.get(r.get("tienda"), 0) + 1
        elegidas.append((sku, cat, nombre, r))
    fm = sum(1 for _, r in finalistas if r.get("tienda") == "mercadolibre")
    DIAG["busqueda"] = (f"Pasaron el historial {len(finalistas)} ({fm} de Meli). Descartes: "
                        + (", ".join(f"{k} {v}" for k, v in sorted(motivos.items(), key=lambda x: -x[1])) or "ninguno"))
    print(DIAG["busqueda"])
    return elegidas, para_revisar, None, elegir_esperas(esperas, quedan, cupo, nombres)


MAX_ESPERA = 0.15   # "Espérate" ocupa como máximo el 15% de lo vigente
MAX_ESPERA_NUEVAS = 10


def elegir_esperas(esperas, quedan, cupo, nombres):
    """Las 'Espérate' más útiles: las que la tienda muestra con más descuento aunque estén a su precio habitual."""
    vig = [o for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA]
    ya = sum(1 for o in vig if o.get("veredicto") == "espera")
    lugar = min(MAX_ESPERA_NUEVAS, int((len(vig) + cupo) * MAX_ESPERA) - ya)
    if lugar <= 0 or not esperas:
        return []
    esperas.sort(key=lambda x: ((x[0].get("percent") or 0), -(x[1]["opiniones"] or 0)))
    out, por_cat = [], {}
    for it, r in esperas:
        if len(out) >= lugar:
            break
        cat = it.get("_cat") or "Hogar y cocina"
        if por_cat.get(cat, 0) >= 3:
            continue
        nombre = limpiar_nombre(r["nombre"], r["marca"])
        if es_duplicado(nombre, nombres):
            continue
        st = revisar_mercadolibre(r["url"])
        time.sleep(PAUSA)
        if st["estado"] != "ok" or abs(st["precio"] - r["hoy"]) > r["hoy"] * 0.01:
            continue
        nombres.append(palabras_clave(nombre))
        por_cat[cat] = por_cat.get(cat, 0) + 1
        out.append((str(it["product_id"]), cat, nombre, r))
    return out


def _palabras(t):
    return {w for w in re.findall(r"[a-z0-9]+", (t or "").lower()) if len(w) > 2}


def knasta_por_nombre(it):
    """Busca en Knasta (solo Mercado Libre) el producto por su nombre: mismo producto si comparte la mayoría de las palabras
    y el precio de hoy está a menos de 10%."""
    pal = _palabras(it.get("title"))
    if len(pal) < 3:
        return None
    q = " ".join((it.get("title") or "").split()[:7])
    d = knasta_json("/results?q=" + urllib.parse.quote(q) + "&partners=mercadolibre")
    time.sleep(1.0)
    mejor, puntos = None, 0.0
    for p in (d or {}).get("products") or []:
        if p.get("retail") != "mercadolibre":
            continue
        pp = _palabras(p.get("title"))
        if not pp:
            continue
        sim = len(pal & pp) / len(pal | pp)
        precio = p.get("current_price") or 0
        if sim >= 0.6 and precio and abs(precio - (it.get("current_price") or 0)) <= precio * 0.10 and sim > puntos:
            mejor, puntos = p, sim
    return mejor


def guardar_precio_meli(it, r):
    """Historial propio de precios de Mercado Libre (para no depender solo de Knasta): un precio por día y producto."""
    if r.get("tienda") != "mercadolibre":
        return
    ruta = os.path.join(CARPETA, "historial-meli.json")
    try:
        h = HIST_MELI if HIST_MELI is not None else json.load(open(ruta, encoding="utf-8"))
    except Exception:
        h = {}
    globals()["HIST_MELI"] = h
    k = str(it.get("product_id"))
    dia = AHORA.strftime("%Y-%m-%d")
    serie = h.setdefault(k, {"nombre": r.get("nombre"), "p": []})["p"]
    if not serie or serie[-1][0] != dia:
        serie.append([dia, r.get("hoy")])
    try:
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump(h, fh, ensure_ascii=False)
    except Exception:
        pass


HIST_MELI = None


def guardar_analizados(analizados):
    """Guarda en el PC todo lo que el robot analizó (60 días), para el futuro buscador «¿Me conviene?»."""
    ruta = os.path.join(CARPETA, "analizados.json")
    try:
        datos = json.load(open(ruta, encoding="utf-8"))
    except Exception:
        datos = {}
    hoy = AHORA.strftime("%Y-%m-%d")
    for it, r in analizados:
        datos[f"{r.get('tienda')}:{it.get('product_id')}"] = {
            "nombre": r.get("nombre"), "marca": r.get("marca"), "tienda": r.get("tienda"), "url": r.get("url"),
            "foto": r.get("foto"), "cat": it.get("_cat"), "hoy": r.get("hoy"), "habitual": r.get("habitual"),
            "minimo": r.get("minimoPrevio"), "dias": r.get("dias"), "rating": r.get("rating"), "opiniones": r.get("opiniones"),
            "veredicto": r.get("veredicto"), "objetivo": r.get("objetivo"), "cartel": it.get("percent"), "fecha": hoy}
    corte = (AHORA - timedelta(days=60)).strftime("%Y-%m-%d")
    datos = {k: v for k, v in datos.items() if v.get("fecha", "") >= corte}
    try:
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump(datos, fh, ensure_ascii=False)
    except Exception as e:
        print("No pude guardar analizados.json:", e)


def url_fal(sku, url=None):
    return url if url and "/product/" in url else f"https://www.falabella.com/falabella-cl/product/{sku}"


def _ruta(u):
    return urllib.parse.unquote(urllib.parse.urlparse(u).path).rstrip("/").lower()


CREATORS_OK = True
DIAG = {}


def _creators_abierta(pg):
    return "login" not in pg.url and pg.locator('textarea[placeholder*="una por l"]').count() > 0


def asegurar_creators(cfg, espera=600):
    """Revisa la sesión de Creators F al empezar. Si está cerrada, avisa por Telegram, abre el inicio de sesión
    en la ventana del robot y espera a Lucas hasta 10 minutos. Devuelve True si quedó abierta."""
    if not NAV or not NAV.ctx:
        return False
    pg = NAV.ctx.new_page()
    try:
        pg.goto(CREATORS, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(4000)
        if _creators_abierta(pg):
            return True
        print("Creators F: la sesión está cerrada. Esperando que Lucas inicie sesión en la ventana del robot (10 min)...")
        tg_avisar(cfg, "🔑 Se cerró la sesión de Creators F. Inicia sesión en la ventana de Edge del robot que está abierta en tu PC "
                       "(no uses el bat 5 mientras corre). Te espero 10 minutos; si no alcanzas, hoy sigo solo con Mercado Libre.")
        fin = time.time() + espera
        while time.time() < fin:
            pg.wait_for_timeout(15000)
            try:
                if "creators.falabella.com" in pg.url and "login" not in pg.url:
                    pg.goto(CREATORS, wait_until="domcontentloaded", timeout=60000)
                    pg.wait_for_timeout(4000)
                    if _creators_abierta(pg):
                        NAV.guardar_sesiones()
                        tg_avisar(cfg, "✅ Sesión de Creators F lista. Sigo con la corrida.")
                        return True
            except Exception:
                pass
        return False
    except Exception as e:
        print("Creators F: no pude revisar la sesión:", e)
        return False
    finally:
        try:
            pg.close()
        except Exception:
            pass


def creators_links(pares):
    """Genera links en Creators F con la sesión de Lucas guardada en el navegador del robot.
    pares: [(código, url de la tienda)]. Devuelve {código: link}."""
    if not NAV.ctx or not pares or not CREATORS_OK:
        return {}
    por_ruta = {_ruta(u): sku for sku, u in pares}
    skus = [sku for sku, _ in pares]
    pg = NAV.ctx.new_page()
    try:
        pg.goto(CREATORS, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(4000)
        caja = pg.locator('textarea[placeholder*="una por l"]').first
        if "login" in pg.url or caja.count() == 0:
            print("Creators F: la sesión no está iniciada en el navegador del robot (usa 5-iniciar-sesion-creators.bat).")
            DIAG["creators_cerrada"] = True
            return {}
        caja.fill("\n".join(u for _, u in pares))
        pg.get_by_role("button", name=re.compile("Generar links", re.I)).first.click()
        pg.wait_for_timeout(8000)
        links = {}
        for pagina in range(1, 6):
            pg.goto(f"{CREATORS}?page={pagina}", wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(2500)
            filas = pg.evaluate("""() => [...document.querySelectorAll('table tr')].map(tr => {
                const a = tr.querySelector('a.tracking-url');
                const p = tr.querySelector('td a[href*="falabella.com/falabella-cl"]');
                return a && p ? [p.href, a.href] : null; }).filter(Boolean)""")
            for href, link in filas:
                sku = por_ruta.get(_ruta(href))
                if sku and sku not in links:  # la tabla parte por los más nuevos
                    links[sku] = link
            if len(links) == len(skus):
                break
        return links
    except Exception as e:
        print("Creators F falló:", e)
        return {}
    finally:
        pg.close()


def armar_oferta(sku, cat, nombre, r, link):
    hoy, hab, mp = r["hoy"], r["habitual"], r["minimoPrevio"]
    pct = round((1 - hoy / hab) * 100)
    if r["veredicto"] == "espera":
        donde = "a su precio habitual" if hoy <= hab * 1.02 else "sobre su precio habitual"
        porque = (f"Hoy está {donde} de los últimos {min(r['dias'], 90)} días y hace poco estuvo a {pesos(mp)}. "
                  f"Te conviene esperar a que baje de {pesos(r['objetivo'])}.")
        horas = 24 * 7
    elif r["veredicto"] == "compra":
        porque = (f"Nunca lo habíamos visto tan barato: su mínimo anterior en {min(r['dias'], 90)} días era {pesos(mp)}."
                  if hoy < mp else f"En su precio más bajo de los últimos {min(r['dias'], 90)} días y {pct}% bajo su precio habitual.")
        horas = 48
    else:
        porque, horas = f"{pct}% bajo su precio habitual de {pesos(hab)}.", 96
    o = {"id": f"{slug(nombre)}-{hoy}", "nombre": nombre, "categoria": cat, "precio": hoy, "minimo": mp, "habitual": hab,
         "veredicto": r["veredicto"], "porque": porque, "link": link,
         "tiendaUrl": r["url"] if r.get("tienda") == "mercadolibre" else url_fal(sku, r.get("url")),
         "knasta": f"https://knasta.cl/detail/{r.get('tienda') or 'falabella'}/{sku}/x",
         "foto": r["foto"] or f"https://media.falabella.com/falabellaCL/{sku}_1/w=400,h=400,fit=pad",
         "verificado": AHORA.strftime(FMT), "vence": (AHORA + timedelta(hours=horas)).strftime(FMT)}
    if r.get("objetivo"):
        o["objetivo"] = r["objetivo"]
    if cat == "Niños y juguetes" and r["veredicto"] != "espera":
        o["colecciones"] = ["Regalos para niños"]
    if r.get("extra"):
        o["extra"] = r["extra"]
    if r.get("pagos"):
        o["pagos"] = r["pagos"]
    return o


CAPTURA_COPIA = """(() => {
  try {
    const c = navigator.clipboard;
    if (c && c.writeText && !c.__lp) {
      const w = c.writeText.bind(c);
      c.writeText = (t) => { window.__copiado = String(t); return w(t).catch(() => {}); };
      c.__lp = 1;
    }
    document.addEventListener('copy', () => {
      try { const t = String(window.getSelection()); if (t) window.__copiado = t; } catch (e) {}
    }, true);
  } catch (e) {}
})();"""
RE_MELI = re.compile(r"https://(?:meli\.la|mercadolibre\.com/sec)/[A-Za-z0-9]+")


def _buscar_link_meli(pg):
    try:
        t = pg.evaluate("() => window.__copiado || ''") or ""
        m = RE_MELI.search(t)
        if m:
            return m.group(0)
    except Exception:
        pass
    for f in pg.frames:
        try:
            txt = f.evaluate("() => [...document.querySelectorAll('input,textarea')].map(e => e.value).join(' ') + ' ' + document.body.innerHTML")
            m = RE_MELI.search(txt or "")
            if m:
                return m.group(0)
        except Exception:
            continue
    return None


def _clic_arriba(pg, patron):
    """Hace clic en el botón con ese texto que esté más arriba (la barra negra de afiliados, no el 'Compartir' de la página)."""
    mejor = None
    for f in pg.frames:
        try:
            loc = f.get_by_text(patron)
            for i in range(min(loc.count(), 8)):
                el = loc.nth(i)
                b = el.bounding_box()
                if b and b["width"] > 0 and (mejor is None or b["y"] < mejor[0]):
                    mejor = (b["y"], el)
        except Exception:
            continue
    if not mejor:
        return False
    try:
        mejor[1].click(timeout=5000)
        return True
    except Exception:
        return False


def meli_links(urls):
    """Abre cada producto de Mercado Libre con la sesión de Lucas y saca el link meli.la de la barra de afiliados. Devuelve {url: link}."""
    links, diag = {}, False
    if not NAV.ctx:
        return links
    try:
        NAV.ctx.add_init_script(CAPTURA_COPIA)
    except Exception:
        pass
    pg = NAV.ctx.new_page()
    for u in urls:
        try:
            pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(5000)
            if re.search(r"/login|/jms/", pg.url) or pg.get_by_text(re.compile(r"^\s*Ingresa\s*$")).count() > 0 and pg.get_by_text(re.compile("Afiliados", re.I)).count() == 0:
                print("Mercado Libre: no hay sesión iniciada en el navegador del robot. Corre 7-iniciar-sesion-meli.bat.")
                break
            link = None
            if _clic_arriba(pg, re.compile(r"^\s*Compartir\s*$", re.I)):
                for _ in range(6):
                    pg.wait_for_timeout(1000)
                    link = _buscar_link_meli(pg)
                    if link:
                        break
                if not link and _clic_arriba(pg, re.compile(r"copiar|generar", re.I)):
                    pg.wait_for_timeout(2000)
                    link = _buscar_link_meli(pg)
            if link:
                links[u] = link
                print(f"  meli.la ✓ {link}")
            else:
                print(f"  sin link de afiliado: {u[:70]}")
                if not diag:
                    diag = True
                    _diagnostico_meli(pg)
            pg.keyboard.press("Escape")
        except Exception as e:
            print(f"  error Mercado Libre: {e}")
        time.sleep(PAUSA)
    try:
        pg.close()
    except Exception:
        pass
    return links


def _diagnostico_meli(pg):
    """Guarda lo que se ve arriba de la página para que Claude ajuste el robot si Mercado Libre cambió la barra."""
    try:
        datos = pg.evaluate("""() => {
          const vis = [...document.querySelectorAll('button,a,[role=button],input,iframe')].map(e => {
            const b = e.getBoundingClientRect();
            return {tag: e.tagName, y: Math.round(b.y), txt: (e.innerText || e.value || e.title || e.src || '').trim().slice(0, 60),
                    cls: String(e.className).slice(0, 60), aria: e.getAttribute('aria-label') || ''};
          }).filter(x => x.y < 260 && (x.txt || x.aria));
          const af = [...document.querySelectorAll('*')].filter(e => /afiliad/i.test(e.className + ' ' + (e.id || ''))).slice(0, 5).map(e => e.outerHTML.slice(0, 600));
          return {url: location.href, arriba: vis.slice(0, 60), afiliados: af, copiado: window.__copiado || ''};
        }""")
        with open(os.path.join(CARPETA, "meli-diagnostico.txt"), "w", encoding="utf-8") as f:
            f.write(json.dumps(datos, ensure_ascii=False, indent=1))
        print("  (guardé meli-diagnostico.txt para que Claude lo revise)")
    except Exception:
        pass


def login_sitio(url, nombre):
    global NAV
    os.environ["ROBOT_VISIBLE"] = "1"
    NAV = Navegador()
    if not NAV.ctx:
        return
    pg = NAV.ctx.new_page()
    pg.goto(url)
    print(f"Inicia sesión en {nombre} en la ventana de Edge que se abrió. Cuando veas tu cuenta, cierra esa ventana.")
    try:
        pg.wait_for_event("close", timeout=0)
    except Exception:
        pass
    NAV.cerrar()
    print("Listo: la sesión quedó guardada en el navegador del robot.")


def login_creators():
    global NAV
    os.environ["ROBOT_VISIBLE"] = "1"
    NAV = Navegador()
    if not NAV.ctx:
        return
    pg = NAV.ctx.new_page()
    pg.goto("https://creators.falabella.com/publisher/dashboard")
    print("Inicia sesión en Creators F en la ventana de Edge que se abrió. Cuando veas tu panel, cierra esa ventana.")
    try:
        pg.wait_for_event("close", timeout=0)
    except Exception:
        pass
    NAV.cerrar()
    print("Listo: la sesión quedó guardada en el navegador del robot.")


# ---------- reglas ----------
def fecha(s):
    try:
        return datetime.strptime(s, FMT).replace(tzinfo=timezone.utc)
    except Exception:
        return None


def main():
    global NAV
    if "--configurar-buffer" in sys.argv:
        configurar_buffer()
        return
    if "--configurar" in sys.argv:
        configurar()
        return
    if "--login-meli" in sys.argv:
        login_sitio("https://www.mercadolibre.cl/afiliados/linkbuilder", "Mercado Libre (tu cuenta de afiliado)")
        return
    if "--login-creators" in sys.argv:
        login_creators()
        return
    prueba = "--prueba" in sys.argv
    cfg = leer_env()
    if "--probar-meli" in sys.argv:  # revisa 8 ofertas de Mercado Libre sin cambiar nada y guarda una página de muestra
        NAV = Navegador()
        try:
            ofertas, _ = gh_bajar(cfg.get("GITHUB_TOKEN"))
            meli = [o for o in ofertas if not _es_fal(o) and "mercadolibre" in (o.get("tiendaUrl") or "")][:8]
            print(f"Revisando {len(meli)} ofertas de Mercado Libre (no se cambia nada)...\n")
            ok = 0
            for i, o in enumerate(meli, 1):
                st = revisar_mercadolibre(o["tiendaUrl"])
                ok += st["estado"] == "ok"
                print(f"{i}. {'✓' if st['estado'] == 'ok' else '✗'} {o['nombre'][:50]}: {st.get('motivo') or pesos(st.get('precio') or 0)}")
                if i == 1:
                    _, _, html = NAV.pedir("https://www.mercadolibre.cl", re.sub(r"^https?://[^/]+", "", o["tiendaUrl"]))
                    with open(os.path.join(CARPETA, "meli-muestra.html"), "w", encoding="utf-8") as f:
                        f.write(html or "")
                time.sleep(PAUSA)
            print(f"\nResultado: {ok} de {len(meli)} con stock. Avísale a Claude.")
        finally:
            NAV.cerrar()
        return
    if "--probar-promos" in sys.argv:  # junta muestras de descuentos con tarjeta/billetera/cupón (no cambia nada)
        NAV = Navegador()
        patron = re.compile(r'"(?:text|label|title|subtitle|description)":"([^"]{0,140}(?:Copec|COPEC|Mercado Pago|Banco|banco|tarjeta|Tarjeta|'
                            r'MACH|Tenpo|Santander|BCI|Scotiabank|Itaú|Itau|Ripley|CMR|Falabella|débito|crédito|cupón|Cupón|OFF)[^"]{0,140})"')
        try:
            ofertas, _ = gh_bajar(cfg.get("GITHUB_TOKEN"))
            meli = [o for o in ofertas if not _es_fal(o) and "mercadolibre" in (o.get("tiendaUrl") or "")][:25]
            fal = [o for o in ofertas if _es_fal(o) and o.get("tiendaUrl")][:12]
            salida, guardada = [], False
            for i, o in enumerate(meli + fal, 1):
                base = "https://www.mercadolibre.cl" if o in meli else "https://www.falabella.com"
                _, _, html = NAV.pedir(base, re.sub(r"^https?://[^/]+", "", o["tiendaUrl"]))
                html = (html or "").replace("\\u002F", "/")
                textos = sorted({t for t in patron.findall(html) if "OFF" in t or re.search(r"Copec|Pago|Banco|banco|tarjeta|Tarjeta|MACH|Tenpo|CMR|cup", t)})
                cup = html.find('"coupons":[')
                precios = re.findall(r'"prices":\[[^\]]{0,600}\]', html)[:2] if o in fal else []
                salida.append(f"\n### {'MELI' if o in meli else 'FALABELLA'} {o['nombre'][:60]} ({o['precio']})")
                salida += ["  " + t for t in textos[:25]]
                if cup >= 0:
                    salida.append("  CUPONES: " + html[cup:cup + 700])
                salida += ["  PRECIOS: " + x for x in precios]
                hay_pago = any(re.search(r"Copec|Mercado Pago|Banco|banco|MACH|Tenpo", t) for t in textos)
                if o in meli and hay_pago and not guardada:
                    with open(os.path.join(CARPETA, "meli-promo.html"), "w", encoding="utf-8") as f:
                        f.write(html)
                    guardada = True
                print(f"{i}. {o['nombre'][:50]}: {len(textos)} textos de promoción{' + cupones' if cup >= 0 else ''}")
                time.sleep(PAUSA)
            with open(os.path.join(CARPETA, "promos-muestra.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(salida))
            print("\nListo: promos-muestra.txt. Avísale a Claude.")
        finally:
            NAV.cerrar()
        return
    if "--historias" in sys.argv:  # solo arma las historias con las ofertas publicadas (sin revisar tiendas)
        NAV = Navegador()
        try:
            ofertas, _ = gh_bajar(cfg.get("GITHUB_TOKEN"))
            generar_historias(ofertas, cfg, enviar="--no-enviar" not in sys.argv)
        finally:
            NAV.cerrar()
        return
    if "--pille-dia" in sys.argv:  # arma la Pillé del día ahora: --pille-dia [normal|adivina|antes|esteoeste] [--no-enviar]
        i = sys.argv.index("--pille-dia")
        formato = sys.argv[i + 1] if len(sys.argv) > i + 1 and not sys.argv[i + 1].startswith("--") else None
        NAV = Navegador()
        try:
            ofertas, _ = gh_bajar(cfg.get("GITHUB_TOKEN"))
            generar_pille_dia(ofertas, cfg, formato, enviar="--no-enviar" not in sys.argv)
        finally:
            NAV.cerrar()
        return
    if "--carrusel" in sys.argv:  # arma un carrusel ahora: --carrusel semana|bajo20|tendencias (por defecto, el del día o semana)
        i = sys.argv.index("--carrusel")
        tipo = sys.argv[i + 1] if len(sys.argv) > i + 1 and not sys.argv[i + 1].startswith("--") else (CARRUSEL_DIA.get(datetime.now().weekday()) or "semana")
        NAV = Navegador()
        try:
            ofertas, _ = gh_bajar(cfg.get("GITHUB_TOKEN"))
            generar_carrusel(ofertas, cfg, tipo, enviar="--no-enviar" not in sys.argv, borrador="--borrador" in sys.argv)
        finally:
            NAV.cerrar()
        return
    if not cfg.get("GITHUB_TOKEN") and not prueba:
        raise SystemExit("Falta GITHUB_TOKEN en robot.env (ver instrucciones al inicio de este archivo).")
    ofertas, sha = gh_bajar(cfg["GITHUB_TOKEN"])
    print(f"{len(ofertas)} ofertas en el archivo. Revisando en las tiendas...\n")
    NAV = Navegador()
    try:
        revisar_todo(ofertas, sha, cfg, prueba)
    finally:
        NAV.cerrar()


def revisar_todo(ofertas, sha, cfg, prueba):
    global CREATORS_OK
    ajustar_piso()
    print(f"Piso {PISO_VIGENTES} · meta {META_VIGENTES} (el piso sube con lo logrado la última semana)")
    CREATORS_OK = prueba or asegurar_creators(cfg)
    # avisos del vigilante de la mañana (GitHub) que antes solo quedaban en un issue que nadie veía
    vg = gh_json("herramientas/vigilante.json")
    DIAG["fotos_rotas"] = sum(1 for p in vg.get("problemas", []) if str(p.get("foto", "ok")).startswith("rota"))

    quedan, salen, bajaron, extendidas, errores, ajustadas = [], [], [], [], [], []
    reparar = []
    # Repetidos: mismo producto publicado dos veces (mismo código de Knasta, mismo id o mismo nombre sin colores) -> sale el más antiguo
    # se queda la publicación más barata de cada producto (en el orden original de la lista)
    vistos_k, vistos_n, vistos_m, repetidas = set(), set(), [], set()
    for o in sorted(ofertas, key=lambda x: x.get("precio") or 0):
        m = re.search(r"/detail/[a-z]+/([^/]+)", o.get("knasta", ""))
        k = m.group(1) if m else o["id"]
        n = palabras_clave(o.get("nombre", ""))
        if k in vistos_k or o["id"] in vistos_k or es_duplicado(o.get("nombre", ""), vistos_n, vistos_m):
            repetidas.add(id(o))
            salen.append((o, "repetida (mismo producto ya publicado más barato)"))
            continue
        vistos_k.update({k, o["id"]})
        vistos_n.add(n)
        vistos_m.append(clave_modelo(o.get("nombre", "")))
    ofertas = [o for o in ofertas if id(o) not in repetidas]
    muestra = None
    if "--muestra" in sys.argv:
        try:
            muestra = int(sys.argv[sys.argv.index("--muestra") + 1])
        except Exception:
            muestra = 10
    for i, o in enumerate(ofertas, 1):
        if muestra is not None and i > muestra:
            quedan.append(o)
            continue
        vence = fecha(o.get("vence", ""))
        if vence and vence < AHORA - timedelta(days=MAX_VENCIDA_DIAS):
            salen.append((o, "vencida hace más de 10 días"))
            continue
        tienda = o.get("tiendaUrl", "") + o.get("link", "")
        if "mercadolibre" in tienda or "meli.la" in tienda:
            if not o.get("tiendaUrl"):
                errores.append((o, "sin tiendaUrl de Mercado Libre"))
                quedan.append(o)
                continue
            r = revisar_mercadolibre(o["tiendaUrl"])
        else:
            sku = sku_falabella(o)
            if not sku:
                errores.append((o, "no encontré el SKU de Falabella"))
                quedan.append(o)
                continue
            r = revisar_falabella(sku, o.get("tiendaUrl"))
        time.sleep(PAUSA)
        nombre = o.get("nombre", o["id"])[:50]
        if r["estado"] == "ok":
            if r.get("extra"):
                o["extra"] = r["extra"]
            else:
                o.pop("extra", None)
            if r.get("pagos"):
                o["pagos"] = r["pagos"]
            else:
                o.pop("pagos", None)
            m = re.search(r"/product/(\d+)$", o.get("tiendaUrl", ""))
            if m and r.get("url") and f"/product/{m.group(1)}/" not in r["url"]:
                reparar.append((o, r["url"]))  # su link apunta a una página que no existe
        if r["estado"] == "error":
            errores.append((o, r["motivo"]))
            quedan.append(o)
            print(f"{i:3}. ?  {nombre}: {r['motivo']}")
            continue
        if r["estado"] == "sacar":
            salen.append((o, r["motivo"]))
            print(f"{i:3}. ✗  {nombre}: {r['motivo']}")
            continue
        precio, publicado = r["precio"], o["precio"]
        if precio > publicado * 1.01:
            # 15 dic: antes salía cualquier oferta que subiera algo. Ahora, si con el precio nuevo sigue siendo oferta
            # según su historial (o es un "Espérate", que sigue valiendo), se queda con el precio actualizado.
            hab, mp = o.get("habitual") or 0, o.get("minimo") or 0
            ahorro = (hab - precio) / hab * 100 if hab else 0
            if o.get("veredicto") == "espera":
                ver_n = "espera"
            elif hab and mp and precio <= mp * 1.03 and ahorro >= (15 if precio > 100000 else 20) and o.get("veredicto") == "compra":
                ver_n = "compra"
            elif hab and ahorro >= 10:
                ver_n = "buen-precio"
            else:
                ver_n = None
            if not ver_n:
                salen.append((o, f"subió de {pesos(publicado)} a {pesos(precio)} y ya no es oferta"))
                print(f"{i:3}. ✗  {nombre}: subió a {pesos(precio)}")
                continue
            o["precio"], o["veredicto"] = precio, ver_n
            if ver_n != "espera":
                o["porque"] = f"{round(ahorro)}% bajo su precio habitual de {pesos(hab)} (revisado hoy)."
            ajustadas.append((o, publicado))
            print(f"{i:3}. ↑  {nombre}: subió a {pesos(precio)}, pero sigue siendo oferta")
            o["verificado"] = AHORA.strftime(FMT)
            o["vence"] = (AHORA + timedelta(hours=48 if ver_n == "compra" else 24 * 7)).strftime(FMT)
            quedan.append(o)
            continue
        convertida = False
        if o.get("veredicto") == "espera" and o.get("objetivo") and precio <= o["objetivo"]:
            hab, mp = o.get("habitual") or precio, o.get("minimo") or precio
            ahorro = (hab - precio) / hab * 100 if hab else 0
            ver_n = "compra" if precio <= mp * 1.03 and ahorro >= (15 if precio > 100000 else 20) else ("buen-precio" if ahorro >= 10 else None)
            if ver_n:
                o["veredicto"], o["precio"] = ver_n, precio
                o["id"] = re.sub(r"-\d+$", "", o["id"]) + f"-{precio}"
                o["porque"] = f"🎯 Llegó al precio que estábamos esperando: {round(ahorro)}% bajo su precio habitual de {pesos(hab)}."
                o.pop("objetivo", None)
                convertida = True
                bajaron.append((o, publicado))
                print(f"{i:3}. 🎯 {nombre}: llegó a su precio objetivo ({pesos(precio)})")
        horas = 48 if o.get("veredicto") == "compra" else 24 * 7
        o["verificado"] = AHORA.strftime(FMT)
        o["vence"] = (AHORA + timedelta(hours=horas)).strftime(FMT)
        if convertida:
            pass
        elif precio < publicado * 0.99:
            o["precio"] = precio
            hab = o.get("habitual") or 0
            if hab and hab > precio and o.get("veredicto") != "espera":
                o["porque"] = f"Bajó a {pesos(precio)}: {round((1 - precio / hab) * 100)}% bajo su precio habitual de {pesos(hab)}."
            bajaron.append((o, publicado))
            print(f"{i:3}. ↓  {nombre}: bajó de {pesos(publicado)} a {pesos(precio)}")
        else:
            extendidas.append(o)
            print(f"{i:3}. ✓  {nombre}")
        quedan.append(o)

    reparados = 0
    if reparar and not prueba and CREATORS_OK:
        nuevos = creators_links([(sku_falabella(o), u) for o, u in reparar])
        for o, u in reparar:
            lk = nuevos.get(sku_falabella(o))
            if lk:
                o["tiendaUrl"], o["link"] = u, lk
                reparados += 1
        print(f"Links reparados: {reparados} de {len(reparar)}")
    revisadas = len(ofertas)
    vigentes = sum(1 for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA)
    resumen = [f"🤖 Robot La Pillé · {datetime.now().strftime('%d-%m %H:%M')}",
               f"Revisadas {revisadas} · quedan {len(quedan)} ({vigentes} vigentes)",
               f"✓ siguen {len(extendidas)} · ↓ bajaron {len(bajaron)} · ↑ subieron pero siguen {len(ajustadas)} · ✗ salen {len(salen)} · ? sin revisar {len(errores)}"
               + (f" · 🔗 links reparados {reparados}" if reparados else "")]
    if not CREATORS_OK and not prueba:
        resumen.insert(1, "🔑 SESIÓN DE CREATORS F CERRADA: hoy busqué y publiqué solo de Mercado Libre"
                       + (f" y quedaron {len(reparar)} links de Falabella por reparar" if reparar else "")
                       + ". Doble clic en 5-iniciar-sesion-creators.bat (con el robot cerrado) e inicia sesión; mañana sigue normal.")
    if salen:
        resumen.append("\nSalen:")
        resumen += [f"- {o.get('nombre', o['id'])[:45]}: {m}" for o, m in salen[:25]]
    if bajaron:
        resumen.append("\nBajaron:")
        resumen += [f"- {o.get('nombre', o['id'])[:45]}: {pesos(p)} → {pesos(o['precio'])}" for o, p in bajaron[:15]]
    if errores:
        resumen.append("\nNo se pudieron revisar (quedan como estaban):")
        resumen += [f"- {o.get('nombre', o['id'])[:45]}: {m}" for o, m in errores[:10]]

    consultadas = revisadas - sum(1 for _, m in salen if m.startswith("vencida"))
    freno = None
    if consultadas and len(errores) / consultadas > 0.30:
        freno = f"más del 30% de las consultas fallaron ({len(errores)} de {consultadas}): puede que una tienda haya cambiado su página o esté bloqueando."
    elif revisadas and len(salen) / revisadas > 0.5 and len(salen) > 10 and "--forzar" not in sys.argv:
        freno = f"iba a sacar {len(salen)} de {revisadas} (más de la mitad)."
    if freno:
        resumen.insert(1, f"⛔ FRENO DE SEGURIDAD: {freno} No subí nada. Revisar con Claude.")

    nuevas = []
    if not freno and "--sin-buscar" not in sys.argv:
        try:
            tend = tendencias_meli(cfg.get("GITHUB_TOKEN"), prueba)
            elegidas, para_revisar, nota, esperas = buscar_nuevas(quedan, tend, sin_falabella=not CREATORS_OK)
            if nota:
                resumen.append("\n" + nota)
            fal = [e for e in elegidas if e[3].get("tienda") != "mercadolibre"]
            mel = [e for e in elegidas if e[3].get("tienda") == "mercadolibre"]
            if elegidas and not prueba:
                links = creators_links([(e[0], url_fal(e[0], e[3].get("url"))) for e in fal]) if fal else {}
                nuevas = [armar_oferta(sku, cat, nom, r, links[sku]) for sku, cat, nom, r in fal if sku in links]
                if len(nuevas) < len(fal) and DIAG.get("creators_cerrada"):
                    resumen.insert(1, f"🔑 SESIÓN DE CREATORS F CERRADA: {len(fal) - len(nuevas)} nuevas de Falabella no se publicaron. Doble clic en 5-iniciar-sesion-creators.bat (con el robot cerrado), inicia sesión y cierra la ventana.")
                elif len(nuevas) < len(fal):
                    resumen.append(f"\n(A {len(fal) - len(nuevas)} de Falabella no les encontré su link en Creators F; se reintentan en la próxima corrida. No es la sesión.)")
                lm = meli_links([e[3]["url"] for e in mel]) if mel else {}
                nm = [armar_oferta(sku, cat, nom, r, lm[r["url"]]) for sku, cat, nom, r in mel if r["url"] in lm]
                if len(nm) < len(mel):
                    resumen.insert(1, f"🔑 SESIÓN DE MERCADO LIBRE CERRADA: {len(mel) - len(nm)} nuevas de Meli no se publicaron. Doble clic en 7-iniciar-sesion-meli.bat, inicia sesión y cierra la ventana.")
                nuevas += nm
                if esperas:  # Espérate: con link de afiliado igual, por si la persona lo necesita ya
                    le = meli_links([e[3]["url"] for e in esperas])
                    ne = [armar_oferta(sku, cat, nom, r, le[r["url"]]) for sku, cat, nom, r in esperas if r["url"] in le]
                    if ne:
                        resumen.append(f"\n⏳ Lista de espera: {len(ne)} nuevas (conviene esperar; con su precio objetivo)")
                        resumen += [f"- {o['nombre'][:45]}: hoy {pesos(o['precio'])}, cómpralo bajo {pesos(o['objetivo'])}" for o in ne]
                    nuevas += ne
            elif elegidas:
                lm = meli_links([e[3]["url"] for e in mel[:3]]) if mel else {}  # en prueba: probar la barra de afiliados con 3
                if mel:
                    resumen.append(f"\nPrueba de links Mercado Libre: {len(lm)} de {min(len(mel), 3)} generados.")
                nuevas = [armar_oferta(sku, cat, nom, r, "(prueba)") for sku, cat, nom, r in elegidas]
            nuevas.sort(key=lambda o: (o["veredicto"] != "compra", o["precio"] / o["habitual"]))
            ofertas_n = [o for o in nuevas if o["veredicto"] != "espera"]
            if ofertas_n:
                resumen.append(f"\nNuevas ({len(ofertas_n)}):")
                resumen += [f"- {'🔥' if o['veredicto'] == 'compra' else '·'} {'[ML] ' if 'mercadolibre' in o['tiendaUrl'] else ''}{o['nombre'][:45]}: {pesos(o['precio'])} "
                            f"({round((1 - o['precio'] / o['habitual']) * 100)}% bajo habitual)" for o in ofertas_n]
            if DIAG.get("busqueda"):
                resumen.append("\n" + DIAG["busqueda"])
            if DIAG.get("historial"):
                resumen.append(DIAG["historial"])
            if para_revisar:
                resumen.append("\nPara revisar (no entraron solas):")
                resumen += [f"- {x}" for x in para_revisar[:10]]
        except Exception as e:
            resumen.append(f"\n⚠ La búsqueda de nuevas falló: {e}")
        quedan = nuevas + quedan
        # ids únicos: dos productos distintos con el mismo nombre y precio (ej. 4 "Cartera Mujer Aldo" a $39.900)
        # tenían el mismo id y se pisaban en la web, la lista de deseos y Telegram
        ids_vistos = set()
        for o in quedan:
            if o["id"] in ids_vistos:
                m = re.search(r"/detail/[a-z]+/([^/]+)", o.get("knasta", "")) or re.search(r"(\d{6,}|MLC\w+)", o.get("tiendaUrl", ""))
                o["id"] = f'{o["id"]}-{(m.group(1) if m else str(len(ids_vistos)))[-6:].lower()}'
            ids_vistos.add(o["id"])
        vig = sum(1 for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA)
        resumen.insert(2, f"Vigentes al final: {vig} (piso {PISO_VIGENTES}, meta {META_VIGENTES})")
        if not prueba:
            anotar_vigentes(vig)

    texto = "\n".join(resumen)
    print("\n" + texto)
    if prueba:
        print("\n(Modo prueba: no subí nada ni avisé por Telegram.)")
        return
    if not freno and (salen or bajaron or extendidas or nuevas or reparados):
        gh_subir(cfg["GITHUB_TOKEN"], quedan, sha, f"Rotación automática del {datetime.now().strftime('%d-%m-%Y')}")
        print("\nSubido a GitHub.")
    tg_avisar(cfg, resumen_corto(resumen, quedan, nuevas, salen, reparados))
    if not freno and "--sin-historias" not in sys.argv:
        try:
            generar_historias(quedan, cfg)
        except Exception as e:
            print("Historias: falló", e)
        try:
            generar_carrusel(quedan, cfg)
        except Exception as e:
            print("Carrusel: falló", e)
        try:
            generar_pille_dia(quedan, cfg)
        except Exception as e:
            print("Pillé del día: falló", e)


if __name__ == "__main__":
    main()
