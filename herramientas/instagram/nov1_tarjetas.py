"""Novedad 1 «Ahora ves cuánto te queda con tu tarjeta» (7 láminas 1080x1350 panorámicas, estilo F3/N1).
Sin nombres de tiendas ni bancos: billetera digital, tarjeta de tienda, tu banco, cupón.
Uso: python herramientas/instagram/nov1_tarjetas.py <carpeta_salida> [ruta_chrome]
"""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from f3_lista import CSS, LOGO, WLOGO, SB, W, H, N  # noqa: E402
from n1_compro_o_espero import EXTRA  # noqa: E402

MAS = """<style>
.fila{display:flex;flex-wrap:wrap;gap:10px;padding:16px 22px 6px;align-items:center}
.fila .lb{font-size:17px;font-weight:800;color:#5b6475;width:100%}
.ch{font-size:19px;font-weight:800;padding:10px 14px;border-radius:999px;background:#fff;border:2px solid #E3E6EC;display:flex;gap:6px;align-items:center}
.ch small{opacity:.55;font-size:15px}
.ch.on{background:#141B2D;color:#fff;border-color:#141B2D;box-shadow:0 0 0 6px rgba(224,36,94,.25)}
.pg{display:inline-block;font-size:17px;font-weight:800;background:#EEF2FB;color:#1E3A78;border-radius:999px;padding:7px 13px;margin:8px 6px 0 0}
.qd{margin-top:12px;background:#FFF3E0;border-radius:14px;padding:12px 14px;font-size:20px;font-weight:800;color:#7A3D00}
.qd small{display:block;font-size:16px;font-weight:600;opacity:.8;margin-top:2px}
.cnt{font-size:18px;font-weight:800;color:#5b6475;padding:4px 22px 0}
.esc{position:relative;z-index:3;margin-top:64px;display:flex;flex-direction:column;gap:22px}
.esc .r{display:flex;align-items:center;justify-content:space-between;background:#fff;border-radius:30px;padding:30px 38px;box-shadow:0 18px 40px rgba(20,27,45,.12)}
.esc .r span{font-size:32px;font-weight:800}.esc .r b{font-size:58px;font-weight:900;letter-spacing:-.03em}
.esc .r.base b{text-decoration:line-through;opacity:.4;font-size:46px}
.esc .r.mejor{background:#141B2D;color:#fff}.esc .r.mejor b{color:#8FD0A6}
</style>"""


def top(i, dark=False):
    c = "#fff" if dark else "#141B2D"
    return f'<div class="top" style="color:{c}">{LOGO}<span class="num">{i}/{N}</span></div>'


def fila(on=None, n=True):
    chips = [("💳", "Billetera digital", 16), ("💳", "Tarjeta de tienda", 13), ("💳", "Tu banco", 9), ("🎟️", "Cupón", 4)]
    h = '<div class="fila"><span class="lb">Descuento extra con:</span>'
    for e, t, k in chips:
        h += f'<span class="ch{" on" if t == on else ""}">{e} {t}{f" <small>{k}</small>" if n else ""}</span>'
    return h + "</div>"


def tarjeta(emoji, fondo, nombre, precio, antes, queda=None, queda_txt="", pagos=()):
    q = f'<div class="qd">💳 Queda en {queda}<small>{queda_txt}</small></div>' if queda else ""
    p = "".join(f'<span class="pg">{x}</span>' for x in pagos)
    return (f'<div class="prod"><div class="im" style="background:{fondo};height:230px;font-size:130px">{emoji}</div><div class="tx">'
            f'<span class="vd pi" style="font-size:20px">🔥 Pillé</span><div class="nm">{nombre}</div>'
            f'<div class="pr">{precio}<s>{antes}</s></div>{q}<div>{p}</div></div></div>')


def s1():
    ph = (f'<div class="ph" style="left:500px;top:640px;transform:rotate(7deg)"><div class="scr">{SB}'
          f'<div class="wh">{WLOGO}<span class="pill">Ofertas</span></div>' + fila("Tarjeta de tienda") +
          tarjeta("👟", "#E4F4EA", "Zapatillas urbanas", "$49.990", "$79.990", "$44.990", "con tarjeta de tienda") + '</div></div>')
    return ('<div class="sl dark" style="left:0;background:radial-gradient(circle at 85% 30%,#3A2A55 0,#141B2D 58%);color:#fff">' + top(1, True) +
            '<div class="paso" style="background:#8FD0A6;color:#141B2D"><b style="background:#E0245E;color:#fff">✨</b>Nuevo en La Pillé</div>'
            '<h2 style="font-size:100px;max-width:960px">Ahora ves cuánto te queda <span style="color:#8FD0A6">con tu tarjeta</span></h2>'
            '<div class="sub" style="max-width:430px;opacity:.85">Billetera digital, tarjeta de tienda, tu banco o un cupón.</div>'
            '<div style="position:absolute;left:84px;top:1150px;font-size:34px;font-weight:900;background:#8FD0A6;color:#141B2D;padding:20px 34px;border-radius:999px;z-index:3">Desliza →</div>'
            + ph + '</div>')


def s2():
    return ('<div class="sl" style="left:1080px;background:#FFDDA8;color:#141B2D">' + top(2) +
            '<div class="paso"><b>!</b>Lo que pasaba</div>'
            '<h2>El precio de la oferta no siempre es el final</h2>'
            '<div class="sub">Pagando con cierto medio de pago o con un cupón, baja todavía más. Pero esa info está escondida en cada tienda.</div>'
            '<div class="esc"><div class="r base"><span>Precio de la oferta</span><b>$49.990</b></div>'
            '<div class="r"><span>💳 Con billetera digital</span><b>$47.990</b></div>'
            '<div class="r mejor"><span>💳 Con tarjeta de tienda</span><b>$44.990</b></div></div></div>')


def s3():
    ph = (f'<div class="ph" style="left:260px;top:600px;transform:rotate(-4deg)"><div class="scr">{SB}'
          f'<div class="wh">{WLOGO}<span class="pill">Ofertas</span></div>' + fila("Tarjeta de tienda") +
          '<div class="cnt">13 ofertas con descuento extra</div>' +
          tarjeta("🧸", "#FDE7EF", "Set de bloques", "$19.990", "$29.990", "$17.990", "con tarjeta de tienda") + '</div></div>')
    return ('<div class="sl" style="left:2160px;background:#BFE8CE;color:#141B2D">' + top(3) +
            '<div class="paso"><b>1</b>Paso uno</div>'
            '<h2>Elige tu medio de pago arriba</h2>'
            '<div class="sub">Te mostramos solo las ofertas que bajan con ese medio.</div>' + ph + '</div>')


def s4():
    ph = (f'<div class="ph" style="left:260px;top:600px;transform:rotate(4deg)"><div class="scr">{SB}'
          f'<div class="wh">{WLOGO}<span class="pill">Ofertas</span></div>' +
          tarjeta("🎧", "#E8EEFA", "Audífonos inalámbricos", "$29.990", "$45.990", "$27.990", "pagando con billetera digital",
                  ("💳 Tu banco · ver condiciones", "🎟️ $28.490 con cupón")) + '</div></div>')
    return ('<div class="sl" style="left:3240px;background:#FFF0DD;color:#141B2D">' + top(4) +
            '<div class="paso"><b>2</b>Paso dos</div>'
            '<h2>Mira cuánto te queda en cada oferta</h2>'
            '<div class="sub">El mejor descuento extra, y el resto justo abajo.</div>' + ph + '</div>')


def s5():
    t = [("#fff", "🧾", "Letra chica a la vista", "Si el descuento tiene tope o condiciones, lo marcamos: «ver condiciones»."),
         ("#8FD0A6", "⚖️", "El veredicto no cambia", "Lo calculamos con el precio que paga cualquiera. Lo de la tarjeta es un extra."),
         ("#FCD3DF", "🔄", "Se actualiza cada noche", "Revisamos las ofertas todos los días; si la promo se acaba, la sacamos.")]
    tiles = "".join(f'<div class="tile" style="background:{b};color:#141B2D"><div class="ic">{e}</div><div><b>{x}</b><span>{y}</span></div></div>'
                    for b, e, x, y in t)
    return ('<div class="sl dark" style="left:4320px;background:#141B2D;color:#fff">' + top(5, True) +
            '<div class="paso" style="background:#8FD0A6;color:#141B2D"><b>✓</b>Como siempre, honestos</div>'
            '<h2>Sin <span style="color:#8FD0A6">letra chica</span> escondida</h2>'
            f'<div style="margin-top:52px;display:flex;flex-direction:column;gap:22px;position:relative;z-index:3">{tiles}</div></div>')


def s6():
    t = [("#fff", "💳", "Billeteras digitales", "Plata en tu cuenta de la app"),
         ("#BFE8CE", "🏬", "Tarjetas de tienda", "El precio especial con su tarjeta"),
         ("#FFDDA8", "🏦", "Bancos", "Promos con tarjetas de crédito o débito"),
         ("#FCD3DF", "🎟️", "Cupones", "Los que cualquiera puede usar")]
    tiles = "".join(f'<div class="tile" style="background:{b};padding:30px 36px"><div class="ic">{e}</div><div><b>{x}</b><span>{y}</span></div></div>'
                    for b, e, x, y in t)
    return ('<div class="sl" style="left:5400px;background:#E0245E;color:#fff">' + top(6, True) +
            '<h2 style="margin-top:80px">Aparecen solos, según las ofertas del día</h2>'
            f'<div style="margin-top:50px;display:flex;flex-direction:column;gap:18px;position:relative;z-index:3;color:#141B2D">{tiles}</div></div>')


def s7():
    return ('<div class="sl" style="left:6480px;background:#8FD0A6;color:#141B2D">' + top(7) +
            '<div style="position:absolute;right:-40px;top:300px;font-size:640px;line-height:1;opacity:.1;z-index:1">💳</div>'
            '<h2 style="margin-top:230px;font-size:112px">Paga menos con lo que <span style="color:#0B5A2E">ya tienes.</span></h2>'
            '<div style="margin-top:70px;display:flex;flex-direction:column;gap:22px;position:relative;z-index:3">'
            '<div style="font-size:42px;font-weight:900;background:#141B2D;color:#fff;padding:28px 36px;border-radius:28px">Pruébalo hoy: <span style="color:#8FD0A6">link en la bio</span></div>'
            '<div style="font-size:40px;font-weight:900;background:#fff;padding:28px 36px;border-radius:28px">🔖 Guárdalo para tu próxima compra</div>'
            '</div><div style="position:absolute;left:84px;bottom:80px;font-size:34px;font-weight:800;opacity:.85;z-index:3">lapille.cl · t.me/lapillecl</div></div>')


def deco():
    path = ('<svg class="path" width="%d" height="%d" style="z-index:1"><path d="M 900 1305 C 1300 1340, 1700 1285, 2160 1310 '
            'S 2950 1335, 3240 1305 S 4000 1290, 4320 1315 S 5150 1340, 5400 1305 S 6200 1290, 6480 1312" fill="none" stroke="#E0245E" stroke-width="10" '
            'stroke-dasharray="4 26" stroke-linecap="round" opacity=".85"/></svg>') % (W * N, H)
    fl = [(1020, 150, 70, "✨"), (2115, 1250, 84, "💳"), (3195, 1245, 80, "🎟️"), (4275, 1250, 84, "🏦"), (5355, 1245, 80, "✅"), (6435, 1250, 80, "💚")]
    return path + "".join(f'<div class="fl" style="left:{x}px;top:{y}px;font-size:{s}px">{e}</div>' for x, y, s, e in fl)


def html():
    return (f'<!doctype html><html><head><meta charset="utf-8">{CSS}{EXTRA}{MAS}</head><body>'
            + s1() + s2() + s3() + s4() + s5() + s6() + s7() + deco() + '</body></html>')


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "posts"
    chrome = sys.argv[2] if len(sys.argv) > 2 else None
    os.makedirs(out, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        pg = b.new_page(viewport={"width": W * N, "height": H})
        pg.set_content(html(), wait_until="load")
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(out, "NOV1-panorama.png"))
        for i in range(N):
            pg.screenshot(path=os.path.join(out, f"NOV1-tarjetas-{i + 1}.png"), clip={"x": i * W, "y": 0, "width": W, "height": H})
        b.close()


if __name__ == "__main__":
    main()
