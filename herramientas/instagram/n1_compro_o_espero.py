"""Carrusel de nutrición N1 «¿Compro o espero? Así decidimos» (7 láminas 1080x1350, panorámico continuo).
Mismo estilo que F3 (lista de deseos). Uso: python herramientas/instagram/n1_compro_o_espero.py <carpeta_salida> [ruta_chrome]
Números reales de la corrida del robot del 14 dic 2026: 773 revisados, 168 con historial a favor, 56 publicados.
"""
import os, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from f3_lista import CSS, LOGO, WLOGO, SB, W, H, N  # noqa: E402

EXTRA = """<style>
.vd{display:inline-flex;align-items:center;gap:10px;font-weight:900;border-radius:999px;padding:10px 20px}
.vd.pi{background:#141B2D;color:#8FD0A6}.vd.bp{background:#E8EEFA;color:#1E3A78}.vd.es{background:#FFF0DD;color:#7A3D00}
.big{font-size:200px;font-weight:900;letter-spacing:-.06em;line-height:.9}
.prod{margin:22px 26px 0;background:#fff;border:2px solid #ECEEF2;border-radius:26px;overflow:hidden}
.prod .im{height:300px;font-size:170px}
.prod .tx{padding:18px 22px 22px}
.prod .nm{font-size:26px;font-weight:700;line-height:1.2;margin-top:12px}
.prod .pr{font-size:44px;font-weight:900;margin-top:6px}.prod .pr s{font-size:22px;font-weight:600;opacity:.45;margin-left:8px}
.prod .why{margin-top:12px;font-size:19px;line-height:1.4;font-weight:600;background:#F6F7F9;border-radius:14px;padding:12px 14px}
.chart{margin:16px 26px 0;background:#fff;border:2px solid #ECEEF2;border-radius:26px;padding:20px 20px 14px}
.chart h4{font-size:22px;font-weight:900;margin:0 0 4px}.chart p{font-size:17px;font-weight:600;opacity:.6;margin:0}
.leg{display:flex;justify-content:space-between;font-size:16px;font-weight:700;opacity:.5;margin-top:6px}
.kpi{display:flex;gap:12px;margin:16px 26px 0}
.kpi div{flex:1;background:#fff;border:2px solid #ECEEF2;border-radius:20px;padding:14px 16px}
.kpi b{display:block;font-size:30px;font-weight:900}.kpi span{font-size:16px;font-weight:700;opacity:.6}
.obj{margin:14px 22px 0;display:flex;justify-content:space-between;align-items:baseline;background:#141B2D;color:#fff;border-radius:18px;padding:16px 20px}
.obj span{font-size:20px;font-weight:800;color:#8FD0A6}.obj b{font-size:36px;font-weight:900}
.btn2{margin:14px 22px 0;border:3px solid #141B2D;border-radius:16px;padding:16px;text-align:center;font-size:21px;font-weight:900}
.btn1{margin:14px 22px 0;background:#8FD0A6;border-radius:16px;padding:16px;text-align:center;font-size:21px;font-weight:900}
.fun{position:relative;z-index:3;margin-top:46px;display:flex;flex-direction:column;align-items:center;gap:18px}
.fun div{border-radius:30px;display:flex;align-items:center;justify-content:space-between;padding:0 44px;color:#141B2D}
.fun b{font-size:86px;font-weight:900;letter-spacing:-.04em}.fun span{font-size:30px;font-weight:800;text-align:right;line-height:1.2}
.vt{border-radius:34px;padding:34px 38px;position:relative;z-index:3}
.vt .vd{font-size:30px}.vt p{font-size:32px;font-weight:700;line-height:1.3;margin:16px 0 0}
</style>"""


def top(i, dark=False):
    c = "#fff" if dark else "#141B2D"
    return f'<div class="top" style="color:{c}">{LOGO}<span class="num">{i}/{N}</span></div>'


def s1():
    ph = (f'<div class="ph" style="left:520px;top:700px;transform:rotate(7deg)"><div class="scr">{SB}'
          f'<div class="wh">{WLOGO}<span class="pill">Ofertas</span></div>'
          '<div class="prod"><div class="im" style="background:#E4F4EA">👟</div><div class="tx">'
          '<span class="vd pi" style="font-size:22px">✓ Pillé</span>'
          '<div class="nm">Zapatillas urbanas</div><div class="pr">$34.990<s>$49.990</s></div>'
          '<div class="why">📉 El precio más bajo de los últimos 90 días.</div></div></div>'
          '<div class="btn1">Ver oferta</div></div></div>')
    return ('<div class="sl dark" style="left:0;background:radial-gradient(circle at 85% 30%,#1F4A3A 0,#141B2D 58%);color:#fff">'
            + top(1, True) +
            '<div class="paso" style="background:#8FD0A6;color:#141B2D"><b style="background:#141B2D;color:#8FD0A6">?</b>Cómo funciona La Pillé</div>'
            '<h2 style="font-size:112px;max-width:940px">¿Compro o espero? <span style="color:#8FD0A6">Te lo decimos.</span></h2>'
            '<div class="sub" style="max-width:420px;opacity:.85">Así decidimos si un descuento de verdad vale la pena.</div>'
            '<div style="position:absolute;left:84px;top:1150px;font-size:34px;font-weight:900;background:#8FD0A6;color:#141B2D;padding:20px 34px;border-radius:999px;z-index:3">Desliza →</div>'
            + ph + '</div>')


def s2():
    return ('<div class="sl" style="left:1080px;background:#FFDDA8;color:#141B2D">' + top(2) +
            '<div class="paso"><b>!</b>El problema</div>'
            '<h2>«Antes $59.990, hoy $29.990.» ¿Y era $59.990 de verdad?</h2>'
            '<div class="sub">El «antes» no siempre es el precio de siempre. Y con 50% de descuento en todos lados, ya no sabes en qué creer.</div>'
            '<div style="position:relative;z-index:3;margin-top:70px;display:flex;gap:26px;align-items:center">'
            '<div style="background:#fff;border-radius:34px;padding:34px 40px;box-shadow:0 24px 50px rgba(20,27,45,.15);transform:rotate(-4deg)">'
            '<div style="font-size:30px;font-weight:700;opacity:.5;text-decoration:line-through">Antes $59.990</div>'
            '<div style="font-size:92px;font-weight:900;letter-spacing:-.04em">$29.990</div>'
            '<div style="display:inline-block;margin-top:8px;background:#E0245E;color:#fff;font-size:36px;font-weight:900;padding:8px 20px;border-radius:14px">-50%</div></div>'
            '<div style="font-size:260px;font-weight:900;color:#E0245E;line-height:1;transform:rotate(10deg)">?</div></div>'
            '<div style="position:absolute;left:84px;bottom:96px;right:84px;font-size:32px;font-weight:800;white-space:nowrap;z-index:3">Por eso no miramos el «antes». Miramos el historial 👉</div></div>')


def chart_svg():
    # Precio de 90 días: alto casi todo el tiempo, con bajadas; hoy en el mínimo.
    pts = [(0, 60), (40, 58), (80, 62), (120, 40), (150, 42), (190, 64), (240, 60), (280, 66), (320, 44), (350, 46),
           (390, 62), (440, 60), (470, 118)]
    poly = " ".join(f"{x + 10},{y + 10}" for x, y in pts)
    area = f"10,150 {poly} 480,150"
    return ('<svg width="100%" height="170" viewBox="0 0 490 170" preserveAspectRatio="none">'
            '<line x1="10" y1="128" x2="480" y2="128" stroke="#8FD0A6" stroke-width="3" stroke-dasharray="8 8"/>'
            f'<polygon points="{area}" fill="rgba(143,208,166,.18)"/>'
            f'<polyline points="{poly}" fill="none" stroke="#141B2D" stroke-width="5" stroke-linejoin="round"/>'
            '<circle cx="480" cy="128" r="11" fill="#E0245E" stroke="#fff" stroke-width="4"/></svg>')


def s3():
    ph = (f'<div class="ph" style="left:260px;top:620px;transform:rotate(-4deg)"><div class="scr">{SB}'
          f'<div class="wh">{WLOGO}<span class="pill">Historial</span></div>'
          '<div class="chart"><h4>Precio de los últimos 90 días</h4><p>Zapatillas urbanas</p>' + chart_svg() +
          '<div class="leg"><span>Hace 90 días</span><span style="color:#E0245E;opacity:1">Hoy</span></div></div>'
          '<div class="kpi"><div><span>Precio habitual</span><b>$49.990</b></div><div><span>Hoy</span><b style="color:#E0245E">$34.990</b></div></div>'
          '<div class="kpi"><div><span>Mínimo en 90 días</span><b>$34.990</b></div><div><span>Ahorro real</span><b>30%</b></div></div>'
          '</div></div>')
    return ('<div class="sl" style="left:2160px;background:#BFE8CE;color:#141B2D">' + top(3) +
            '<div class="paso"><b>1</b>Paso uno</div>'
            '<h2>Revisamos 90 días de historial</h2>'
            '<div class="sub">Comparamos el precio de hoy con lo que costó de verdad estos 3 meses.</div>' + ph + '</div>')


def s4():
    v = [("#fff", "pi", "✓ Pillé", "Precio más bajo (o casi) de los últimos 90 días y al menos 20% bajo lo habitual."),
         ("#fff", "bp", "Buen precio", "Más barato que lo habitual, aunque no es su mínimo histórico."),
         ("#fff", "es", "⏳ Espérate", "Hoy está a su precio de siempre y hace poco estuvo bastante más barato.")]
    tiles = "".join(f'<div class="vt" style="background:{b}"><span class="vd {c}">{t}</span><p>{x}</p></div>' for b, c, t, x in v)
    return ('<div class="sl dark" style="left:3240px;background:#141B2D;color:#fff">' + top(4, True) +
            '<div class="paso" style="background:#8FD0A6;color:#141B2D"><b>2</b>Paso dos</div>'
            '<h2>Le damos un <span style="color:#8FD0A6">veredicto</span></h2>'
            '<div class="sub" style="opacity:.85">Nada de «ofertón» para todo. Una respuesta clara:</div>'
            f'<div style="margin-top:44px;display:flex;flex-direction:column;gap:22px;color:#141B2D">{tiles}</div></div>')


def s5():
    ph = (f'<div class="ph" style="left:260px;top:620px;transform:rotate(4deg)"><div class="scr">{SB}'
          f'<div class="wh">{WLOGO}<span class="pill">Lista de espera</span></div>'
          '<div class="prod" style="border-color:#F1D9B5"><div class="im" style="background:#E8EEFA;height:150px;font-size:100px">🎧</div><div class="tx">'
          '<span class="vd es" style="font-size:22px">⏳ Espérate</span>'
          '<div class="nm">Audífonos inalámbricos</div><div class="pr">$39.990</div>'
          '<div class="why">Hoy está a su precio habitual. Hace unas semanas estuvo bastante más barato.</div></div></div>'
          '<div class="obj"><span>Cómpralo bajo</span><b>$32.990</b></div>'
          '<div class="btn2">Si lo necesitas ya, ver en la tienda</div></div></div>')
    return ('<div class="sl" style="left:4320px;background:#FFF0DD;color:#141B2D">' + top(5) +
            '<div class="paso"><b>3</b>Paso tres</div>'
            '<h2>Y si conviene esperar, te decimos a cuánto</h2>'
            '<div class="sub">Con el precio al que vale la pena comprarlo. Si lo necesitas ya, igual puedes.</div>' + ph + '</div>')


def s6():
    f = [(820, "#fff", "773", "productos revisados<br>en una noche"),
         (680, "#BFE8CE", "168", "con historial<br>a su favor"),
         (540, "#8FD0A6", "56", "llegaron<br>a La Pillé")]
    fun = "".join(f'<div style="width:{w}px;height:190px;background:{b}"><b>{n}</b><span>{t}</span></div>' for w, b, n, t in f)
    return ('<div class="sl dark" style="left:5400px;background:radial-gradient(circle at 20% 80%,#1F4A3A 0,#141B2D 60%);color:#fff">' + top(6, True) +
            '<div class="paso" style="background:#E0245E"><b style="background:#fff;color:#E0245E">✓</b>Nuestra regla</div>'
            '<h2>Si el descuento no es real, <span style="color:#8FD0A6">no sale.</span></h2>'
            f'<div class="fun">{fun}</div>'
            '<div style="position:absolute;left:84px;right:84px;bottom:90px;font-size:30px;font-weight:700;opacity:.8;z-index:3">'
            'Una noche normal de nuestro robot: revisa cientos de productos de las principales tiendas online de Chile y deja pasar solo los que valen la pena.</div></div>')


def s7():
    return ('<div class="sl" style="left:6480px;background:#8FD0A6;color:#141B2D">' + top(7) +
            '<div style="position:absolute;right:-60px;top:330px;font-size:700px;font-weight:900;line-height:1;color:rgba(20,27,45,.08);z-index:1">?</div>'
            '<h2 style="margin-top:230px;font-size:116px">Compra tranquilo. <span style="color:#0B5A2E">Nosotros revisamos.</span></h2>'
            '<div style="margin-top:70px;display:flex;flex-direction:column;gap:22px;position:relative;z-index:3">'
            '<div style="font-size:42px;font-weight:900;background:#141B2D;color:#fff;padding:28px 36px;border-radius:28px">Ofertas de hoy: <span style="color:#8FD0A6">link en la bio</span></div>'
            '<div style="font-size:40px;font-weight:900;background:#fff;padding:28px 36px;border-radius:28px">🔖 Guárdalo para tu próxima compra</div>'
            '</div><div style="position:absolute;left:84px;bottom:80px;font-size:34px;font-weight:800;opacity:.85;z-index:3">lapille.cl · t.me/lapillecl</div></div>')


def deco():
    path = ('<svg class="path" width="%d" height="%d" style="z-index:1"><path d="M 900 1305 C 1300 1340, 1700 1285, 2160 1310 '
            'S 2950 1335, 3240 1305 S 4000 1290, 4320 1315 S 5150 1340, 5400 1305 S 6200 1290, 6480 1312" fill="none" stroke="#E0245E" stroke-width="10" '
            'stroke-dasharray="4 26" stroke-linecap="round" opacity=".85"/></svg>') % (W * N, H)
    fl = [(1020, 150, 70, "✨"), (2115, 1250, 84, "🔍"), (3195, 1245, 80, "📉"), (4275, 1250, 84, "⏳"), (5355, 1245, 80, "✅"), (6435, 1250, 80, "💚")]
    return path + "".join(f'<div class="fl" style="left:{x}px;top:{y}px;font-size:{s}px">{e}</div>' for x, y, s, e in fl)


def html():
    return (f'<!doctype html><html><head><meta charset="utf-8">{CSS}{EXTRA}</head><body>'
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
        pg.screenshot(path=os.path.join(out, "N1-panorama.png"))
        for i in range(N):
            pg.screenshot(path=os.path.join(out, f"N1-compro-o-espero-{i + 1}.png"), clip={"x": i * W, "y": 0, "width": W, "height": H})
        b.close()


if __name__ == "__main__":
    main()
