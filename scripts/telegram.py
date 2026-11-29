"""Publica en el canal de Telegram las ofertas nuevas de ofertas.json.

Uso:
  python scripts/telegram.py nuevas   -> solo las que no estaban en el commit anterior
  python scripts/telegram.py todas    -> todas las vigentes
Variables: TELEGRAM_BOT_TOKEN (secreto), TELEGRAM_CHAT (ej. @lapillecl), SITIO, DRY_RUN=1 para probar.
"""
import json, os, subprocess, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT = os.environ.get("TELEGRAM_CHAT", "@lapillecl")
SITIO = os.environ.get("SITIO", "https://lapillecl.github.io")
DRY = os.environ.get("DRY_RUN") == "1"
MAX_POR_ENVIO = 10
HASHTAGS_FALABELLA = "#Publicidad #CreatorsF #EnlaceReferido #OpiniónPersonal"


def pesos(n):
    return "$" + f"{int(round(n)):,}".replace(",", ".")


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def vigente(o):
    v = o.get("vence")
    if not v:
        return True
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")) > datetime.now(timezone.utc)
    except ValueError:
        return True


def vence_texto(o):
    v = o.get("vence")
    if not v:
        return ""
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return ""
    # Hora de Chile continental en verano (UTC-3)
    from datetime import timedelta
    d = d - timedelta(hours=3)
    dias = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
    return f"⏳ Vence: {dias[d.weekday()]} {d.day}, {d:%H:%M}"


def leer_actual():
    with open("ofertas.json", encoding="utf-8") as f:
        return json.load(f)


def leer_anterior():
    try:
        raw = subprocess.run(["git", "show", "HEAD~1:ofertas.json"], capture_output=True, text=True, check=True).stdout
        return json.loads(raw)
    except Exception:
        return []


def texto(o):
    precio, habitual = o["precio"], o["habitual"]
    ahorro = habitual - precio
    if o.get("veredicto") == "espera":
        cabeza = "⚠️ <b>No caigas</b>"
        veredicto = f"⏳ <b>Espérate.</b> {esc(o.get('porque', ''))}"
    else:
        cabeza = "🔥 <b>Pillé</b>"
        veredicto = f"✅ <b>Compra.</b> {esc(o.get('porque', ''))}"
    lineas = [
        cabeza,
        f"<b>{esc(o['nombre'])}</b>",
        "",
        f"💰 <b>{pesos(precio)}</b>" + (f" · Ahorras {pesos(ahorro)} vs. su precio habitual ({pesos(habitual)})" if ahorro > 0 else ""),
        veredicto,
    ]
    vt = vence_texto(o)
    if vt:
        lineas.append(vt)
    if "creators.falabella.com" in o.get("link", ""):
        lineas += ["", HASHTAGS_FALABELLA]
    return "\n".join(lineas)


def api(metodo, datos):
    if DRY:
        print(f"[prueba] {metodo}: {json.dumps(datos, ensure_ascii=False)[:400]}")
        return {"ok": True}
    url = f"https://api.telegram.org/bot{TOKEN}/{metodo}"
    req = urllib.request.Request(url, data=json.dumps(datos).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": e.read().decode()[:300]}


def publicar(o):
    botones = {"inline_keyboard": [[
        {"text": "Ver oferta", "url": o["link"]},
        {"text": "Más ofertas", "url": f"{SITIO}/#o-{o['id']}"},
    ]]}
    cuerpo = texto(o)
    foto = o.get("foto", "")
    if "mlstatic.com" in foto and foto.endswith(".webp"):
        foto = foto[:-5] + ".jpg"  # Telegram no acepta webp como foto
    if foto:
        r = api("sendPhoto", {"chat_id": CHAT, "photo": foto, "caption": cuerpo, "parse_mode": "HTML", "reply_markup": botones})
        if r.get("ok"):
            return True
        print("sendPhoto falló, envío sin foto:", r.get("error") or r)
    r = api("sendMessage", {"chat_id": CHAT, "text": cuerpo, "parse_mode": "HTML", "reply_markup": botones, "disable_web_page_preview": True})
    if not r.get("ok"):
        print("sendMessage falló:", r.get("error") or r)
    return bool(r.get("ok"))


def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "nuevas"
    if not TOKEN and not DRY:
        sys.exit("Falta el secreto TELEGRAM_BOT_TOKEN.")
    actuales = [o for o in leer_actual() if vigente(o) and o.get("link")]
    if modo == "nuevas":
        antes = {o.get("id") for o in leer_anterior()}
        actuales = [o for o in actuales if o.get("id") not in antes]
    actuales = actuales[:MAX_POR_ENVIO]
    print(f"Ofertas a publicar: {len(actuales)}")
    fallas = 0
    for o in actuales:
        if not publicar(o):
            fallas += 1
        time.sleep(3)
    if fallas:
        sys.exit(f"{fallas} publicaciones fallaron.")


if __name__ == "__main__":
    main()
