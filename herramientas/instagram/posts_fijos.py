"""Genera los posts fijos y educativos de Instagram de La Pillé (carruseles 1080x1350).
Uso: python herramientas/instagram/posts_fijos.py <carpeta_salida> [ruta_chrome]
"""
import os, sys
from playwright.sync_api import sync_playwright

CSS = """<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800;900&display=swap" rel="stylesheet">
<style>*{box-sizing:border-box}body{margin:0;width:1080px;height:1350px;overflow:hidden;font-family:Inter,system-ui,sans-serif}
.s{position:absolute;inset:0;padding:90px 90px 80px;display:flex;flex-direction:column}
.navy{background:#141B2D;color:#fff}.white{background:#F6F7F9;color:#141B2D}
.top{display:flex;justify-content:space-between;align-items:center}
.marca{display:flex;align-items:center;gap:16px;font-size:38px;font-weight:900;letter-spacing:-.03em}
.logo{width:62px;height:62px;border-radius:16px;background:#141B2D;display:flex;align-items:center;justify-content:center}
.navy .logo{background:#22304D}.logo i{width:36px;height:12px;border-radius:6px;background:#8FD0A6;position:relative;display:block}
.logo i:before{content:"";position:absolute;left:-3px;top:-6px;width:24px;height:24px;border-radius:50%;background:#fff}
.num{font-size:28px;font-weight:700;opacity:.6}
.kick{margin-top:auto;font-size:32px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:#1F7A4D}.navy .kick{color:#8FD0A6}
h1{margin:18px 0 0;font-size:96px;line-height:1.0;font-weight:900;letter-spacing:-.045em}
h1 em{font-style:normal;color:#8FD0A6}.white h1 em{color:#1F7A4D}
h2{margin:40px 0 0;font-size:66px;line-height:1.05;font-weight:900;letter-spacing:-.035em}
.sub{margin-top:28px;font-size:40px;line-height:1.35;font-weight:600;opacity:.8}
.items{margin-top:44px;display:flex;flex-direction:column;gap:24px}
.it{display:flex;gap:28px;align-items:flex-start;background:#fff;border:2px solid #E6E8EE;border-radius:30px;padding:34px 36px}
.navy .it{background:#1E2740;border-color:#2B3654}
.n{flex:none;width:72px;height:72px;border-radius:20px;background:#141B2D;color:#8FD0A6;font-size:34px;font-weight:900;display:flex;align-items:center;justify-content:center}
.navy .n{background:#8FD0A6;color:#141B2D}
.it div b{display:block;font-size:44px;line-height:1.15}.it div span{display:block;margin-top:8px;font-size:34px;line-height:1.35;opacity:.75;font-weight:500}
.items,.ver{margin-top:auto!important;margin-bottom:auto}
.ver{margin-top:50px;border-radius:34px;padding:44px}.ver .tag{display:inline-block;font-size:40px;font-weight:900;padding:12px 28px;border-radius:999px}
.ver p{margin:30px 0 0;font-size:50px;line-height:1.3;font-weight:700}.ver small{display:block;margin-top:22px;font-size:38px;line-height:1.35;font-weight:500;opacity:.8}
.cta{margin-top:auto;display:flex;flex-direction:column;gap:16px}.cta div{font-size:40px;font-weight:800}.cta div span{color:#8FD0A6}
.bar{margin-top:40px;height:22px;border-radius:11px;background:linear-gradient(90deg,#8FD0A6,#E6E8EE 60%,#F0B36B);position:relative}
.bar i{position:absolute;top:-12px;width:46px;height:46px;border-radius:50%;background:#141B2D;border:6px solid #fff}
.lbl{margin-top:16px;display:flex;justify-content:space-between;font-size:28px;font-weight:700;opacity:.7}
.foot{margin-top:auto;font-size:30px;font-weight:700;opacity:.65}
</style>"""

LOGO = '<div class="marca"><span class="logo"><i></i></span>La Pillé</div>'


def slide(cls, body, i, n):
    return f'<!doctype html><html><head><meta charset="utf-8">{CSS}</head><body><div class="s {cls}"><div class="top">{LOGO}<span class="num">{i}/{n}</span></div>{body}</div></body></html>'


def portada(kick, titulo, sub=""):
    return ("navy", f'<div class="kick">{kick}</div><h1>{titulo}</h1>' + (f'<div class="sub">{sub}</div>' if sub else "") +
            '<div class="foot" style="margin-top:60px">Desliza →</div>')


def puntos(titulo, items, navy=False, foot=""):
    its = "".join(f'<div class="it"><span class="n">{k + 1}</span><div><b>{a}</b><span>{b}</span></div></div>' for k, (a, b) in enumerate(items))
    return ("navy" if navy else "white", f'<h2>{titulo}</h2><div class="items">{its}</div>' + (f'<div class="foot">{foot}</div>' if foot else ""))


def veredicto(nombre, bg, fg, frase, detalle, pos):
    return ("white", f'<h2>Cómo leer nuestros veredictos</h2><div class="bar"><i style="left:{pos}"></i></div>'
            '<div class="lbl"><span>Mínimo de 90 días</span><span>Precio habitual</span></div>'
            f'<div class="ver" style="background:{bg};color:{fg}"><span class="tag" style="background:{fg};color:{bg}">{nombre}</span>'
            f'<p>{frase}</p><small>{detalle}</small></div>')


def cierre(titulo="¿Te sirvió?", lineas=None):
    lineas = lineas or ["<span>Guárdalo</span> para tu próxima compra", "<span>Compártelo</span> con quien está cotizando regalos",
                        "Ofertas verificadas todos los días: <span>link en la bio</span>"]
    return ("navy", f'<h1 style="margin-top:auto">{titulo}</h1><div class="cta" style="margin-top:60px">' +
            "".join(f"<div>{l}</div>" for l in lineas) + '<div style="opacity:.6;font-size:34px">lapille.cl · t.me/lapillecl</div></div>')


POSTS = {
 "F1-que-es-la-pille": [
  portada("Bienvenido a La Pillé", "Las mejores ofertas de Chile, <em>verificadas.</em>", "Regala más, paga menos."),
  puntos("Qué hacemos por ti", [
   ("Revisamos el historial de precios", "90 días de cada producto, para saber cuánto cuesta de verdad."),
   ("Te decimos si el descuento es real", "Si el «antes» está inflado, la oferta no sale."),
   ("Te mostramos el precio final", "Con el cupón o la tarjeta, cuando lo hay."),
   ("Y si conviene esperar", "Aunque eso signifique no venderte nada hoy.")]),
  cierre("Compra con datos, no con apuro.", ["Ofertas nuevas cada día: <span>link en la bio</span>",
                                             "Las mejores, directo a tu celular: <span>canal de Telegram</span>",
                                             "<span>Guarda</span> este post para volver"]),
 ],
 "F2-como-leer-los-veredictos": [
  portada("Guía rápida", "¿Pillé, Buen precio o <em>Espérate</em>?", "Así decidimos cada veredicto."),
  veredicto("Pillé", "#E4F4EA", "#0B5A2E", "Está en su precio más bajo, o muy cerca, y el ahorro es real.",
            "Es el mejor momento para comprarlo. Son las que llegan al canal.", "4%"),
  veredicto("Buen precio", "#E8EEFA", "#1E3A78", "Está bajo su precio habitual, pero ha estado más barato.",
            "Si lo necesitas ahora, conviene. Si no te urge, puede bajar más.", "35%"),
  veredicto("Espérate", "#FFF0DD", "#7A3D00", "Estuvo bastante más barato hace poco, o el descuento está inflado.",
            "Lo mostramos igual, para que no caigas. Mejor esperar.", "82%"),
  cierre(),
 ],
 "F3-lista-de-deseos": [
  portada("Nuevo en La Pillé", "Arma tu lista de deseos y <em>compártela</em>.", "Para que te regalen lo que de verdad quieres."),
  puntos("Así funciona", [
   ("Marca con un corazón", "Lo que te guste en lapille.cl. No necesitas crear cuenta."),
   ("Abre «Mi lista»", "Ponle tu nombre."),
   ("Mándala por WhatsApp", "A tu pareja, familia o amigo secreto.")]),
  cierre("Son todas ofertas reales. Así que no hay excusa.", ["Arma la tuya: <span>link en la bio</span>",
                                                              "<span>Etiqueta</span> a quien te tiene que regalar"]),
 ],
 "E1-descuento-real-o-inflado": [
  portada("Antes de comprar", "¿Descuento real o <em>inflado</em>?", "3 pasos para saberlo en 1 minuto."),
  puntos("Revisa esto", [
   ("Mira el historial, no el «antes»", "El precio tachado lo pone la tienda. El historial muestra lo que costó de verdad."),
   ("Compara contra su precio habitual", "Lo que costó la mayor parte de los últimos meses."),
   ("Fíjate si subió justo antes", "Un precio que sube días antes de la oferta infla el descuento.")]),
  ("white", '<h2>Ejemplo</h2><div class="items"><div class="it"><span class="n">$</span><div><b>«Antes $59.990, hoy $39.990 (-33%)»</b>'
            '<span>Si en los últimos 90 días casi siempre costó $42.990, el ahorro real es $3.000, no $20.000.</span></div></div>'
            '<div class="it"><span class="n">✓</span><div><b>Eso es lo que revisamos por ti</b><span>En cada oferta de La Pillé, antes de publicarla.</span></div></div></div>'),
  cierre(),
 ],
 "E2-el-truco-del-precio-antes": [
  portada("Ojo con esto", "El truco del <em>«precio antes»</em>", "Por qué el precio tachado no siempre dice la verdad."),
  puntos("Cómo funciona", [
   ("El «antes» lo define la tienda", "Puede ser un precio que el producto casi nunca tuvo."),
   ("Mientras más alto el «antes», mayor el %", "Y más tentador se ve el descuento."),
   ("El historial no miente", "Muestra a cuánto se vendió realmente, día a día.")]),
  puntos("Qué hacer", [
   ("Ignora el % de descuento", "Fíjate en el precio final."),
   ("Busca el precio habitual", "Si el de hoy está bajo ese, es una oferta real."),
   ("Si no tienes tiempo", "En La Pillé ya lo revisamos por ti.")], navy=True),
  cierre(),
 ],
 "E3-cuando-conviene-esperar": [
  portada("Comprar o esperar", "¿Cuándo conviene <em>esperar</em>?", "No toda oferta es para hoy."),
  puntos("Espera si…", [
   ("Estuvo más barato hace poco", "Es probable que vuelva a bajar."),
   ("El descuento sale de un «antes» inflado", "No estás ahorrando lo que dice."),
   ("No lo necesitas ya", "En fechas como el CyberDay suele haber mejores precios.")]),
  puntos("Compra ahora si…", [
   ("Está en su mínimo de 90 días", "Es lo que llamamos Pillé."),
   ("Quedan pocas tallas o unidades", "Las buenas ofertas se agotan rápido."),
   ("Lo necesitas y está bajo su precio habitual", "Es un buen precio, aunque no el mejor.")], navy=True),
  cierre(),
 ],
 "E4-cupones-precio-final": [
  portada("Paga todavía menos", "El precio de oferta no siempre es el <em>final</em>.", "Cupones y tarjetas que bajan el precio."),
  puntos("Dónde mirar", [
   ("Cupones de la tienda", "Algunos productos tienen un cupón extra, por ejemplo por seguir a la tienda."),
   ("Precio con tarjeta", "Algunas tiendas tienen un precio más bajo pagando con su tarjeta."),
   ("Compra mínima", "Revisa si el cupón pide un monto mínimo.")]),
  ("white", '<h2>En La Pillé</h2><div class="items"><div class="it"><span class="n">$</span><div><b>Te mostramos el precio final</b>'
            '<span>Cuando una oferta tiene cupón o precio con tarjeta, verás «Queda en $X» bajo el precio.</span></div></div>'
            '<div class="it"><span class="n">✓</span><div><b>Busca la colección «Bajan con cupón»</b><span>En la portada de lapille.cl.</span></div></div></div>'),
  cierre(),
 ],
 "E5-regalos-sin-pagar-de-mas": [
  portada("Navidad", "5 errores al comprar regalos con <em>descuento</em>", "Y cómo evitarlos."),
  puntos("Evita esto", [
   ("Dejarse llevar por el %", "Mira el precio final y su historial."),
   ("Comprar todo el último día", "Las mejores ofertas se agotan antes."),
   ("No revisar tallas y stock", "Sobre todo en ropa y zapatillas.")]),
  puntos("Y esto", [
   ("Olvidar cupones y tarjetas", "Pueden bajar el precio unos miles más."),
   ("Regalar a ciegas", "Pídele a la persona su lista de deseos.")], navy=True),
  cierre(),
 ],
 "E6-como-elegimos-las-ofertas": [
  portada("Detrás de La Pillé", "Cómo elegimos cada <em>oferta</em>", "Lo que revisamos antes de publicar."),
  puntos("Nuestros filtros", [
   ("Historial suficiente", "Sin datos para comprobar el precio, no se publica."),
   ("Buenas opiniones", "Productos con buena nota de quienes ya los compraron."),
   ("Stock real", "Revisamos la tienda: que se pueda comprar y que haya tallas."),
   ("Precio verificado", "El precio de la tienda tiene que coincidir con el historial.")]),
  ("navy", '<h2>Y lo más importante</h2><div class="sub" style="font-size:48px;opacity:1">Si el descuento está inflado, <b style="color:#8FD0A6">no sale</b>.'
           ' Aunque eso signifique no mostrarte nada ese día.</div>'),
  cierre(),
 ],
}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "posts"
    chrome = sys.argv[2] if len(sys.argv) > 2 else None
    os.makedirs(out, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for nombre, slides in POSTS.items():
            for i, (cls, body) in enumerate(slides, 1):
                pg.set_content(slide(cls, body, i, len(slides)), wait_until="load", timeout=30000)
                pg.wait_for_timeout(250)
                pg.screenshot(path=os.path.join(out, f"{nombre}-{i}.png"))
        b.close()


if __name__ == "__main__":
    main()
