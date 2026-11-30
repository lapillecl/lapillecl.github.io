"""'Las pilladas de la semana': publicación de los viernes en el canal de Telegram.

Elige las 5 mejores Pillé vigentes (mayor ahorro real, máximo 2 por categoría, variedad de precios) y, si hay,
una de "Mejor esperar" para mostrar que también avisamos cuando no conviene. Los links van a las páginas de la web
(o/<id>.html), que se ven con foto y precio al reenviar por WhatsApp.
Variables: TELEGRAM_BOT_TOKEN (secreto), TELEGRAM_CHAT, SITIO, DRY_RUN=1 para probar sin publicar.
"""
import json, os, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT = os.environ.get("TELEGRAM_CHAT", "@lapillecl")
SITIO = os.environ.get("SITIO", "https://lapillecl.github.io").rstrip("/")
DRY = os.environ.get("DRY_RUN") == "1"
AHORA = datetime.now(timezone.utc)


def pesos(n):
    return "$" + f"{int(round(float(n))):,}".replace(",", ".")


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def vence(o):
    try:
        return datetime.fromisoformat(str(o.get("vence")).replace("Z", "+00:00"))
    except ValueError:
        return AHORA + timedelta(days=30)


def pct(o):
    h, p = float(o.get("habitual") or 0), float(o.get("precio") or 0)
    return (h - p) / h if h > 0 else 0


def elegir(ofertas):
    pilles = [o for o in ofertas if (o.get("veredicto") or "compra") == "compra" and vence(o) > AHORA + timedelta(hours=6)]
    pilles.sort(key=lambda o: -pct(o))
    elegidas, por_cat = [], {}
    for o in pilles:  # máximo 2 por categoría
        c = o.get("categoria", "")
        if por_cat.get(c, 0) >= 2:
            continue
        elegidas.append(o)
        por_cat[c] = por_cat.get(c, 0) + 1
        if len(elegidas) == 5:
            break
    if elegidas and not any(float(o["precio"]) < 20000 for o in elegidas):  # al menos una bajo $20 mil si existe
        barata = next((o for o in pilles if float(o["precio"]) < 20000 and o not in elegidas), None)
        if barata:
            elegidas[-1] = barata
    espera = sorted([o for o in ofertas if o.get("veredicto") == "espera" and vence(o) > AHORA],
                    key=lambda o: float(o.get("precio", 0)) - float(o.get("minimo", 0)), reverse=True)
    return elegidas, (espera[0] if espera else None)


def mensaje(elegidas, espera):
    hoy = (AHORA - timedelta(hours=3)).strftime("%d-%m")
    lineas = ["🔥 <b>Las pilladas de la semana</b>", "Las mejores ofertas que revisamos, con su historial real de precios:", ""]
    for i, o in enumerate(elegidas, 1):
        lineas.append(f"{i}. <a href=\"{SITIO}/o/{o['id']}.html\">{esc(o['nombre'])}</a>")
        lineas.append(f"    <b>{pesos(o['precio'])}</b> · {round(pct(o) * 100)}% bajo su precio habitual")
    if espera:
        lineas += ["", "⏳ <b>Y una que conviene esperar:</b>",
                   f"<a href=\"{SITIO}/o/{espera['id']}.html\">{esc(espera['nombre'])}</a>: hace poco estuvo a {pesos(espera['minimo'])}."]
    lineas += ["", f"Precios revisados al {hoy}; pueden cambiar en la tienda.",
               "¿Alguien anda buscando regalo? Reenvíale este mensaje 🎁"]
    return "\n".join(lineas)


def main():
    if not TOKEN and not DRY:
        sys.exit("Falta el secreto TELEGRAM_BOT_TOKEN.")
    with open("ofertas.json", encoding="utf-8") as f:
        ofertas = json.load(f)
    elegidas, espera = elegir(ofertas)
    if len(elegidas) < 3:
        print(f"Solo hay {len(elegidas)} Pillé vigentes: esta semana no se publica el resumen.")
        return
    texto = mensaje(elegidas, espera)
    datos = {"chat_id": CHAT, "text": texto, "parse_mode": "HTML", "disable_web_page_preview": True,
             "reply_markup": {"inline_keyboard": [[{"text": "Ver todas las ofertas", "url": SITIO + "/"}]]}}
    if DRY:
        print("[prueba]\n" + texto)
        return
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=json.dumps(datos).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print("Publicado:", json.loads(r.read()).get("ok"))
    except urllib.error.HTTPError as e:
        sys.exit("Telegram rechazó el mensaje: " + e.read().decode()[:300])


if __name__ == "__main__":
    main()
