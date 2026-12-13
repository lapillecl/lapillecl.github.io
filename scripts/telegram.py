"""Mantiene el canal de Telegram al día con ofertas.json.

Uso:
  python scripts/telegram.py publicar -> publica las "Pillé" (veredicto compra) vigentes que aún no salieron,
                                         y luego da de baja las vencidas o retiradas
  python scripts/telegram.py vencer   -> solo da de baja las vencidas o retiradas
  python scripts/telegram.py todas    -> vuelve a publicar todas las Pillé vigentes (ojo: duplica)

Registro: publicadas.json guarda el mensaje de cada oferta publicada, para poder editarlo cuando vence.
Dar de baja = editar el mensaje: se tacha, se quita el link de la tienda y queda un botón a la web.
Variables: TELEGRAM_BOT_TOKEN (secreto), TELEGRAM_CHAT (ej. @lapillecl), SITIO, DRY_RUN=1 para probar.
"""
import json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT = os.environ.get("TELEGRAM_CHAT", "@lapillecl")
SITIO = os.environ.get("SITIO", "https://lapille.cl")
DRY = os.environ.get("DRY_RUN") == "1"
MAX_POR_ENVIO = 10
MAX_POR_DIA = 10  # Pillé nuevas por día (hora de Chile); las que sobran salen al día siguiente
HASHTAGS_FALABELLA = "#Publicidad #CreatorsF #EnlaceReferido #OpiniónPersonal"
REGISTRO = "publicadas.json"


def pesos(n):
    return "$" + f"{int(round(n)):,}".replace(",", ".")


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fecha(v):
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None


def vigente(o):
    d = fecha(o.get("vence")) if o.get("vence") else None
    return d is None or d > datetime.now(timezone.utc)


def es_pille(o):
    return (o.get("veredicto") or "compra") == "compra"


def vence_texto(o):
    d = fecha(o.get("vence")) if o.get("vence") else None
    if not d:
        return ""
    d = d.astimezone(timezone.utc) - timedelta(hours=3)  # Chile continental, horario de verano
    dias = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
    return f"⏳ Vence: {dias[d.weekday()]} {d.day}, {d:%H:%M}"


def leer(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def guardar_registro(reg):
    with open(REGISTRO, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)
        f.write("\n")


def texto(o):
    precio, habitual = o["precio"], o["habitual"]
    ahorro = habitual - precio
    lineas = [
        "🔥 <b>Pillé</b>",
        f"<b>{esc(o['nombre'])}</b>",
        "",
        f"💰 <b>{pesos(precio)}</b>" + (f" · Ahorras {pesos(ahorro)} vs. su precio habitual ({pesos(habitual)})" if ahorro > 0 else ""),
        f"✅ <b>Compra.</b> {esc(o.get('porque', ''))}",
    ]
    ex = o.get("extra") or {}
    if ex.get("precio") and ex["precio"] < precio:
        lineas.insert(4, f"🎟️ Queda en <b>{pesos(ex['precio'])}</b> {esc(ex.get('texto', ''))}")
    vt = vence_texto(o)
    if vt:
        lineas.append(vt)
    if "creators.falabella.com" in o.get("link", ""):
        lineas += ["", HASHTAGS_FALABELLA]
    return "\n".join(lineas)


def texto_baja(r, motivo):
    cabeza = "⌛ <b>Esta oferta ya venció</b>" if motivo == "vencio" else "❌ <b>Ya no está a este precio</b>"
    return "\n".join([
        cabeza,
        f"<s>{esc(r.get('nombre', ''))} a {pesos(r.get('precio', 0))}</s>",
        "",
        "Las ofertas vigentes están en la web 👇",
    ])


def api(metodo, datos):
    if DRY:
        print(f"[prueba] {metodo}: {json.dumps(datos, ensure_ascii=False)[:300]}")
        return {"ok": True, "result": {"message_id": 0}}
    url = f"https://api.telegram.org/bot{TOKEN}/{metodo}"
    req = urllib.request.Request(url, data=json.dumps(datos).encode(), headers={"Content-Type": "application/json"})
    for intento in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return {"ok": False, "error": e.read().decode()[:300]}
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            # corte de red pasajero (p. ej. "Connection reset by peer"): esperar y reintentar
            print(f"  Red: {e}; reintento {intento + 1}/3")
            time.sleep(5 * (intento + 1))
    return {"ok": False, "error": "sin conexión con Telegram tras 4 intentos"}


def publicar(o):
    """Devuelve el registro del mensaje publicado, o None si falló."""
    botones = {"inline_keyboard": [[
        {"text": "Ver oferta", "url": o["link"]},
        {"text": "Más ofertas", "url": f"{SITIO}/#o-{o['id']}"},
    ]]}
    cuerpo = texto(o)
    foto = o.get("foto", "")
    if "mlstatic.com" in foto and foto.endswith(".webp"):
        foto = foto[:-5] + ".jpg"  # Telegram no acepta webp como foto
    base = {"nombre": o["nombre"], "precio": o["precio"], "vence": o.get("vence", ""), "estado": "activa", "publicada": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if foto:
        r = api("sendPhoto", {"chat_id": CHAT, "photo": foto, "caption": cuerpo, "parse_mode": "HTML", "reply_markup": botones})
        if r.get("ok"):
            return dict(base, message_id=r["result"]["message_id"], foto=True)
        print("sendPhoto falló, envío sin foto:", r.get("error") or r)
    r = api("sendMessage", {"chat_id": CHAT, "text": cuerpo, "parse_mode": "HTML", "reply_markup": botones, "disable_web_page_preview": True})
    if r.get("ok"):
        return dict(base, message_id=r["result"]["message_id"], foto=False)
    print("sendMessage falló:", r.get("error") or r)
    return None


def dar_de_baja(reg, ofertas):
    """Edita los mensajes de ofertas vencidas o retiradas de ofertas.json."""
    vigentes = {o.get("id"): o for o in ofertas if vigente(o) and es_pille(o) and o.get("link")}
    todas = {o.get("id"): o for o in ofertas}
    ahora = datetime.now(timezone.utc)
    cambios = 0
    for oid, r in reg.items():
        if r.get("estado") != "activa" or not r.get("message_id"):
            continue
        o = vigentes.get(oid)
        if o and o.get("precio") == r.get("precio"):
            if o.get("vence") and o.get("vence") != r.get("vence"):
                r["vence"] = o["vence"]  # se volvió a verificar y se extendió
            continue
        actual = todas.get(oid) or r
        d = fecha(actual.get("vence")) if actual.get("vence") else None
        motivo = "vencio" if d and d <= ahora else "retirada"
        botones = {"inline_keyboard": [[{"text": "Ver ofertas vigentes", "url": SITIO}]]}
        datos = {"chat_id": CHAT, "message_id": r["message_id"], "parse_mode": "HTML", "reply_markup": botones}
        if r.get("foto", True):
            res = api("editMessageCaption", dict(datos, caption=texto_baja(r, motivo)))
        else:
            res = api("editMessageText", dict(datos, text=texto_baja(r, motivo), disable_web_page_preview=True))
        err = str(res.get("error", ""))
        if res.get("ok") or "not modified" in err or "not found" in err or "can't be edited" in err:
            r["estado"] = "vencida" if motivo == "vencio" else "retirada"
            r["baja"] = ahora.strftime("%Y-%m-%dT%H:%M:%SZ")
            cambios += 1
            print(f"Baja: {oid} ({r['estado']})")
        else:
            print(f"No se pudo dar de baja {oid}:", err or res)
        time.sleep(1)
    return cambios


def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "publicar"
    if modo == "nuevas":
        modo = "publicar"
    if not TOKEN and not DRY:
        sys.exit("Falta el secreto TELEGRAM_BOT_TOKEN.")
    ofertas = leer("ofertas.json", [])
    reg = leer(REGISTRO, {})
    fallas = 0

    if modo in ("publicar", "todas"):
        pilles = [o for o in ofertas if vigente(o) and es_pille(o) and o.get("link")]
        if modo == "publicar":
            pilles = [o for o in pilles if o.get("id") not in reg]
        hoy_cl = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
        def dia_cl(r):
            try:
                return (datetime.strptime(r.get("publicada", ""), "%Y-%m-%dT%H:%M:%SZ") - timedelta(hours=3)).date()
            except ValueError:
                return None
        ya_hoy = sum(1 for r in reg.values() if dia_cl(r) == hoy_cl)
        pilles = pilles[:max(0, min(MAX_POR_ENVIO, MAX_POR_DIA - ya_hoy))]
        print(f"Ofertas a publicar: {len(pilles)}")
        for o in pilles:
            r = publicar(o)
            if r:
                reg[o["id"]] = r
                guardar_registro(reg)
            else:
                fallas += 1
            time.sleep(3)

    bajas = dar_de_baja(reg, ofertas)
    print(f"Ofertas dadas de baja: {bajas}")
    guardar_registro(reg)
    if fallas:
        sys.exit(f"{fallas} publicaciones fallaron.")


if __name__ == "__main__":
    main()
