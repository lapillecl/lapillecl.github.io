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
  py robot.py --prueba     revisa y muestra el resultado, sin subir nada
  py robot.py              revisa, sube y avisa
  py robot.py --forzar     igual, pero sin el freno de "sacar más de la mitad" (solo si Claude lo revisó)

Configuración: archivo robot.env en la misma carpeta (nunca se sube a GitHub):
  GITHUB_TOKEN=...          token "fine-grained" con permiso Contents: Read and write SOLO en lapillecl/lapillecl.github.io
  TELEGRAM_BOT_TOKEN=...    token del bot de La Pillé (el mismo del secreto de GitHub)
  TELEGRAM_CHAT_ID=...      opcional: si falta, el robot lo busca solo (escríbele /start al bot antes)
"""
import base64, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


class _Doble:
    """Escribe la salida en pantalla y en robot-ultimo.log (para revisar después)."""
    def __init__(self, a, b):
        self.a, self.b = a, b
    def write(self, t):
        self.a.write(t); self.b.write(t)
    def flush(self):
        self.a.flush(); self.b.flush()


try:
    sys.stdout = _Doble(sys.stdout, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "robot-ultimo.log"),
                                         "w", encoding="utf-8"))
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
    if r.get("motivo") == "ya no existe en la tienda" and url_tienda and "/product/" in url_tienda:
        r2 = _revisar_falabella(sku, re.sub(r"^https?://[^/]+", "", url_tienda))
        if r2["estado"] != "sacar" or r2.get("motivo") != "ya no existe en la tienda":
            return r2 if r2["estado"] != "error" else {"estado": "error", "motivo": "no se pudo confirmar si existe"}
    return r


def _revisar_falabella(sku, ruta=None):
    st, url, html = NAV.navegar("https://www.falabella.com" + (ruta or "/falabella-cl/search?Ntt=" + urllib.parse.quote(sku)))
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
    v = next((x for x in vs if str(x.get("id")) == sku), vs[0])
    comprables = sum(1 for x in vs if x.get("isPurchaseable"))
    precios = []
    for p in v.get("prices") or []:
        if p.get("crossed") or "cmr" in str(p.get("type", "")).lower():
            continue  # precio tachado o precio solo con tarjeta CMR: no es el que paga cualquiera
        val = p.get("price")
        val = val[0] if isinstance(val, list) and val else val
        n = num(val)
        if n:
            precios.append(n)
    precio = min(precios) if precios else None
    res = {"precio": precio, "variantes": f"{comprables}/{len(vs)}"}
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
    t = html.lower()
    m = re.search(r'itemprop="price"\s+content="([\d.]+)"', html) or re.search(r'"price":\s*(\d{4,8})', html)
    precio = int(float(m.group(1))) if m else None
    if re.search(r"publicaci[oó]n pausada|publicaci[oó]n finalizada|este producto no est[aá] disponible", t):
        return {"estado": "sacar", "motivo": "publicación pausada o finalizada", "precio": precio}
    if not re.search(r"comprar ahora|agregar al carrito", t):
        return {"estado": "sacar", "motivo": "sin botón de compra", "precio": precio}
    if not precio:
        return {"estado": "error", "motivo": "no se encontró el precio"}
    return {"estado": "ok", "precio": precio}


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


# ---------- reglas ----------
def fecha(s):
    try:
        return datetime.strptime(s, FMT).replace(tzinfo=timezone.utc)
    except Exception:
        return None


def main():
    if "--configurar" in sys.argv:
        configurar()
        return
    prueba = "--prueba" in sys.argv
    cfg = leer_env()
    if not cfg.get("GITHUB_TOKEN") and not prueba:
        raise SystemExit("Falta GITHUB_TOKEN en robot.env (ver instrucciones al inicio de este archivo).")
    ofertas, sha = gh_bajar(cfg["GITHUB_TOKEN"])
    print(f"{len(ofertas)} ofertas en el archivo. Revisando en las tiendas...\n")
    global NAV
    NAV = Navegador()
    try:
        revisar_todo(ofertas, sha, cfg, prueba)
    finally:
        NAV.cerrar()


def revisar_todo(ofertas, sha, cfg, prueba):

    quedan, salen, bajaron, extendidas, errores = [], [], [], [], []
    muestra = None
    if "--muestra" in sys.argv:
        try:
            muestra = int(sys.argv[sys.argv.index("--muestra") + 1])
        except Exception:
            muestra = 10
    for i, o in enumerate(ofertas, 1):
        if muestra and i > muestra:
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
            salen.append((o, f"subió de {pesos(publicado)} a {pesos(precio)}"))
            print(f"{i:3}. ✗  {nombre}: subió a {pesos(precio)}")
            continue
        horas = 48 if o.get("veredicto") == "compra" else 24 * 7
        o["verificado"] = AHORA.strftime(FMT)
        o["vence"] = (AHORA + timedelta(hours=horas)).strftime(FMT)
        if precio < publicado * 0.99:
            o["precio"] = precio
            hab = o.get("habitual") or 0
            if hab and hab > precio:
                o["porque"] = f"Bajó a {pesos(precio)}: {round((1 - precio / hab) * 100)}% bajo su precio habitual de {pesos(hab)}."
            bajaron.append((o, publicado))
            print(f"{i:3}. ↓  {nombre}: bajó de {pesos(publicado)} a {pesos(precio)}")
        else:
            extendidas.append(o)
            print(f"{i:3}. ✓  {nombre}")
        quedan.append(o)

    revisadas = len(ofertas)
    vigentes = sum(1 for o in quedan if (fecha(o.get("vence", "")) or AHORA) > AHORA)
    resumen = [f"🤖 Robot La Pillé · {datetime.now().strftime('%d-%m %H:%M')}",
               f"Revisadas {revisadas} · quedan {len(quedan)} ({vigentes} vigentes)",
               f"✓ siguen {len(extendidas)} · ↓ bajaron {len(bajaron)} · ✗ salen {len(salen)} · ? sin revisar {len(errores)}"]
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

    texto = "\n".join(resumen)
    print("\n" + texto)
    if prueba:
        print("\n(Modo prueba: no subí nada ni avisé por Telegram.)")
        return
    if not freno and (salen or bajaron or extendidas):
        gh_subir(cfg["GITHUB_TOKEN"], quedan, sha, f"Rotación automática del {datetime.now().strftime('%d-%m-%Y')}")
        print("\nSubido a GitHub.")
    tg_avisar(cfg, texto)


if __name__ == "__main__":
    main()
