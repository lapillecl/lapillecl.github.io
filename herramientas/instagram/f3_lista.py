"""Carrusel F3 «Arma tu lista de deseos y compártela» (7 láminas 1080x1350, panorámico continuo).
Uso: python herramientas/instagram/f3_lista.py <carpeta_salida> [ruta_chrome]
"""
import os, sys
from playwright.sync_api import sync_playwright

W, H, N = 1080, 1350, 7

CSS = """<style>*{box-sizing:border-box;margin:0}
body{width:%dpx;height:%dpx;overflow:hidden;font-family:Inter,system-ui,sans-serif;position:relative;background:#141B2D}
.sl{position:absolute;top:0;width:1080px;height:1350px;overflow:hidden;padding:84px 84px 0}
.top{display:flex;justify-content:space-between;align-items:center;position:relative;z-index:3}
.marca{display:flex;align-items:center;gap:16px;font-size:38px;font-weight:900;letter-spacing:-.03em}
.logo{width:62px;height:62px;border-radius:16px;background:#141B2D;display:flex;align-items:center;justify-content:center}
.logo i{width:36px;height:12px;border-radius:6px;background:#8FD0A6;position:relative;display:block}
.logo i:before{content:"";position:absolute;left:-3px;top:-6px;width:24px;height:24px;border-radius:50%%;background:#fff}
.num{font-size:28px;font-weight:800;padding:10px 22px;border-radius:999px;background:rgba(20,27,45,.1)}
.dark .top .logo{background:#2A3658}.dark .num{background:rgba(255,255,255,.12)}
.paso{display:inline-flex;align-items:center;gap:14px;margin-top:58px;font-size:30px;font-weight:900;letter-spacing:.06em;text-transform:uppercase;padding:12px 26px 12px 12px;border-radius:999px;background:#141B2D;color:#fff;position:relative;z-index:3}
.paso b{width:48px;height:48px;border-radius:50%%;background:#E0245E;display:flex;align-items:center;justify-content:center;font-size:28px}
h2{margin-top:26px;font-size:78px;line-height:1.0;font-weight:900;letter-spacing:-.045em;position:relative;z-index:3}
.sub{margin-top:20px;font-size:36px;line-height:1.3;font-weight:600;opacity:.75;position:relative;z-index:3}
/* teléfono */
.ph{position:absolute;width:560px;height:1140px;border-radius:78px;background:#0E1220;padding:16px;box-shadow:0 50px 90px rgba(10,14,30,.35),inset 0 0 0 3px #2A3350;z-index:2}
.scr{width:100%%;height:100%%;border-radius:62px;background:#F6F7F9;overflow:hidden;position:relative;color:#141B2D}
.isl{position:absolute;top:18px;left:50%%;transform:translateX(-50%%);width:150px;height:40px;border-radius:20px;background:#0E1220;z-index:5}
.sb{height:76px;display:flex;justify-content:space-between;align-items:flex-end;padding:0 46px 6px;font-size:22px;font-weight:800}
.wh{display:flex;align-items:center;justify-content:space-between;padding:14px 26px;background:#fff;border-bottom:2px solid #ECEEF2}
.wh .m{display:flex;align-items:center;gap:10px;font-size:26px;font-weight:900;letter-spacing:-.03em}
.wh .logo{width:40px;height:40px;border-radius:11px}.wh .logo i{width:24px;height:8px}.wh .logo i:before{width:16px;height:16px;top:-4px;left:-2px}
.pill{font-size:20px;font-weight:800;padding:10px 16px;border-radius:999px;background:#141B2D;color:#fff;display:flex;gap:8px;align-items:center}
.pill.on{background:#E0245E;box-shadow:0 0 0 6px rgba(224,36,94,.2)}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;padding:20px}
.cd{background:#fff;border-radius:22px;overflow:hidden;border:2px solid #ECEEF2}
.im{height:190px;display:flex;align-items:center;justify-content:center;font-size:104px;position:relative}
.hrt{position:absolute;top:12px;right:12px;width:52px;height:52px;border-radius:50%%;background:#fff;display:flex;align-items:center;justify-content:center;font-size:26px;color:#9AA1B2;box-shadow:0 4px 12px rgba(0,0,0,.12)}
.hrt.on{background:#E0245E;color:#fff}
.cd .tx{padding:12px 14px 16px}.tg{display:inline-block;font-size:15px;font-weight:900;padding:5px 11px;border-radius:999px;background:#141B2D;color:#8FD0A6}
.tg.bp{background:#E8EEFA;color:#1E3A78}
.cd .nm{font-size:19px;font-weight:700;margin-top:8px;line-height:1.2}.cd .pr{font-size:27px;font-weight:900;margin-top:4px}
.cd .pr s{font-size:17px;font-weight:600;opacity:.45;margin-left:6px}
.rip{position:absolute;border-radius:50%%;border:5px solid #E0245E}
.toast{position:absolute;left:50%%;transform:translateX(-50%%);top:150px;background:#141B2D;color:#fff;font-size:22px;font-weight:800;padding:16px 26px;border-radius:999px;white-space:nowrap;box-shadow:0 12px 30px rgba(0,0,0,.25);z-index:4}
.lh{padding:26px 28px 6px}.lh h3{font-size:36px;font-weight:900;letter-spacing:-.03em;line-height:1.1}.lh p{font-size:19px;line-height:1.4;margin-top:10px;opacity:.7;font-weight:500}
.inp{margin:18px 28px 6px;border:3px solid #141B2D;border-radius:18px;padding:16px 20px;font-size:26px;font-weight:800;display:flex;align-items:center;gap:4px;background:#fff}
.inp small{font-size:17px;font-weight:700;opacity:.5;margin-right:8px}.car{width:3px;height:30px;background:#E0245E}
.row{display:flex;gap:16px;align-items:center;margin:12px 28px 0;background:#fff;border:2px solid #ECEEF2;border-radius:20px;padding:12px}
.row .th{flex:none;width:92px;height:92px;border-radius:16px;display:flex;align-items:center;justify-content:center;font-size:56px}
.row .nm{font-size:20px;font-weight:700;line-height:1.2}.row .pr{font-size:25px;font-weight:900;margin-top:4px}
.row .pr s{font-size:16px;font-weight:600;opacity:.45;margin-left:6px}
.btns{display:flex;flex-direction:column;gap:12px;margin:20px 28px}
.bt{border-radius:18px;padding:20px;text-align:center;font-size:24px;font-weight:900}
.bt.wa{background:#25A35A;color:#fff}.bt.ln{border:3px solid #141B2D}
.bt.rg{background:#E0245E;color:#fff;font-size:18px;padding:11px;border-radius:12px;margin-top:8px}
/* chat */
.ch{background:#EFE7DC;height:100%%}
.chh{display:flex;align-items:center;gap:16px;padding:16px 24px;background:#1F7A4D;color:#fff}
.av{width:62px;height:62px;border-radius:50%%;background:#F0B36B;display:flex;align-items:center;justify-content:center;font-size:30px}
.chh b{font-size:26px;display:block}.chh span{font-size:18px;opacity:.8}
.msgs{padding:24px 20px;display:flex;flex-direction:column;gap:16px}
.bb{max-width:84%%;padding:16px 18px;border-radius:22px;font-size:23px;line-height:1.35;font-weight:500;box-shadow:0 2px 3px rgba(0,0,0,.08)}
.bb.yo{align-self:flex-end;background:#D3F5C8;border-top-right-radius:6px}.bb.el{align-self:flex-start;background:#fff;border-top-left-radius:6px}
.bb .hr{display:block;text-align:right;font-size:15px;opacity:.5;margin-top:6px}
.prev{background:#fff;border-radius:16px;overflow:hidden;margin-bottom:12px}
.prev .pi{height:150px;background:linear-gradient(135deg,#FCD3DF,#FFE3B8);display:flex;align-items:center;justify-content:center;gap:10px;font-size:56px}
.prev .pt{padding:12px 14px}.prev .pt b{font-size:21px;display:block}.prev .pt span{font-size:17px;opacity:.6}
.lk{color:#1E6FD9;font-weight:600}
/* panorama */
.path{position:absolute;left:0;top:0;z-index:1;pointer-events:none}
.fl{position:absolute;z-index:4;line-height:1}
.tile{border-radius:34px;padding:38px 40px;display:flex;gap:28px;align-items:center}
.tile .ic{flex:none;width:96px;height:96px;border-radius:26px;background:#fff;display:flex;align-items:center;justify-content:center;font-size:52px}
.tile b{display:block;font-size:44px;font-weight:900;letter-spacing:-.02em;line-height:1.1}.tile span{display:block;font-size:30px;font-weight:600;margin-top:8px;opacity:.75;line-height:1.3}
</style>""" % (W * N, H)

LOGO = '<div class="marca"><span class="logo"><i></i></span>La Pillé</div>'
WLOGO = '<div class="m"><span class="logo"><i></i></span>La Pillé</div>'
SB = '<div class="isl"></div><div class="sb"><span>20:41</span><span>●●● 5G ▮</span></div>'


def top(i, dark=False):
    c = "#fff" if dark else "#141B2D"
    return f'<div class="top" style="color:{c}">{LOGO}<span class="num">{i}/{N}</span></div>'


def card(emo, bg, nm, pr, antes, tag="Pillé", on=False):
    t = f'<span class="tg{"" if tag == "Pillé" else " bp"}">{tag}</span>'
    return (f'<div class="cd"><div class="im" style="background:{bg}">{emo}<span class="hrt{" on" if on else ""}">{"♥" if on else "♡"}</span></div>'
            f'<div class="tx">{t}<div class="nm">{nm}</div><div class="pr">{pr}<s>{antes}</s></div></div></div>')


def row(emo, bg, nm, pr, antes, extra=""):
    return (f'<div class="row"><div class="th" style="background:{bg}">{emo}</div><div style="flex:1"><div class="nm">{nm}</div>'
            f'<div class="pr">{pr}<s>{antes}</s></div>{extra}</div></div>')


PROD = [("👟", "#E4F4EA", "Zapatillas urbanas", "$34.990", "$49.990", "Pillé"),
        ("🎧", "#E8EEFA", "Audífonos bluetooth", "$19.990", "$27.990", "Buen precio"),
        ("🧴", "#FCE4EC", "Perfume 100 ml", "$29.990", "$44.990", "Pillé"),
        ("🧸", "#FFF1DC", "Set de bloques 500 piezas", "$14.990", "$21.990", "Pillé")]


def s1():
    ph1 = (f'<div class="ph" style="left:540px;top:720px;transform:rotate(8deg)"><div class="scr">{SB}'
           f'<div class="wh">{WLOGO}<span class="pill on">♥ Mi lista (3)</span></div>'
           '<div class="lh"><h3>🎁 La lista de deseos de Cami</h3><p>Todas son ofertas reales. Así que no hay excusa 😉</p></div>'
           + "".join(row(e, b, n, p, a) for e, b, n, p, a, _ in [PROD[0], PROD[2], PROD[3]]) + '</div></div>')
    return ('<div class="sl dark" style="left:0;background:radial-gradient(circle at 85% 30%,#3A2350 0,#141B2D 55%);color:#fff">'
            + top(1, True) +
            '<div class="paso" style="background:#E0245E"><b style="background:#fff;color:#E0245E">✦</b>Nuevo en La Pillé</div>'
            '<h2 style="font-size:104px;max-width:900px">Arma tu lista de deseos y <span style="color:#FF7DA5">compártela.</span></h2>'
            '<div class="sub" style="max-width:420px;opacity:.85">Para que te regalen lo que de verdad quieres.</div>'
            '<div style="position:absolute;left:84px;top:1150px;font-size:34px;font-weight:900;background:#8FD0A6;color:#141B2D;padding:20px 34px;border-radius:999px;z-index:3">Desliza →</div>'
            + ph1 + '</div>')


def s2():
    cards = "".join(card(e, b, n, p, a, t, on=(k == 0)) for k, (e, b, n, p, a, t) in enumerate(PROD))
    ph = (f'<div class="ph" style="left:260px;top:560px"><div class="scr">{SB}'
          f'<div class="wh">{WLOGO}<span class="pill on">♥ Mi lista (1)</span></div>'
          '<div class="toast">❤️ Agregado a tu lista</div>'
          f'<div class="grid">{cards}</div>'
          '<div class="rip" style="left:200px;top:186px;width:76px;height:76px;opacity:.9"></div>'
          '<div class="rip" style="left:180px;top:166px;width:116px;height:116px;opacity:.45"></div>'
          '<div class="rip" style="left:160px;top:146px;width:156px;height:156px;opacity:.2"></div>'
          '<div class="fl" style="left:226px;top:240px;font-size:96px;transform:rotate(-12deg)">👆</div>'
          '</div></div>')
    return ('<div class="sl" style="left:1080px;background:#BFE8CE;color:#141B2D">' + top(2) +
            '<div class="paso"><b>1</b>Paso uno</div>'
            '<h2>Toca el <span style="color:#E0245E">♥</span> en lo que te guste</h2>'
            '<div class="sub">En lapille.cl. Sin crear cuenta.</div>' + ph + '</div>')


def s3():
    ph = (f'<div class="ph" style="left:260px;top:560px;transform:rotate(-4deg)"><div class="scr">{SB}'
          f'<div class="wh">{WLOGO}<span class="pill">♥ Mi lista (3)</span></div>'
          '<div class="lh"><h3>🎁 Mi lista de deseos</h3><p>Todas son ofertas reales, verificadas con su historial de precios.</p></div>'
          '<div class="inp"><small>Tu nombre</small>Cami<span class="car"></span></div>'
          + "".join(row(e, b, n, p, a) for e, b, n, p, a, _ in [PROD[0], PROD[2], PROD[3]]) +
          '<div class="btns"><div class="bt wa">Enviar por WhatsApp</div><div class="bt ln">Copiar link</div></div></div></div>')
    return ('<div class="sl" style="left:2160px;background:#FFDDA8;color:#141B2D">' + top(3) +
            '<div class="paso"><b>2</b>Paso dos</div>'
            '<h2>Abre «Mi lista» y ponle tu nombre</h2>'
            '<div class="sub">Ahí quedan guardadas todas tus ofertas.</div>' + ph + '</div>')


def s4():
    ph = ('<div class="ph" style="left:260px;top:560px;transform:rotate(4deg)"><div class="scr"><div class="ch">'
          '<div class="isl"></div><div class="sb" style="background:#1F7A4D;color:#fff"><span>20:42</span><span>●●● 5G ▮</span></div>'
          '<div class="chh"><span style="font-size:30px">‹</span><div class="av">🙂</div><div><b>Mati 💚</b><span>en línea</span></div></div>'
          '<div class="msgs">'
          '<div class="bb yo"><div class="prev"><div class="pi">👟🧴🧸</div><div class="pt"><b>La lista de deseos de Cami</b><span>lapille.cl</span></div></div>'
          'Amor, mi lista para Navidad 🎄 <span class="lk">lapille.cl/lista…</span><span class="hr">20:42 ✓✓</span></div>'
          '<div class="bb el">¿Y son ofertas de verdad? 🤨<span class="hr">20:43</span></div>'
          '<div class="bb yo">Todas verificadas con su historial 😌<span class="hr">20:43 ✓✓</span></div>'
          '<div class="bb el">Ya po, no tengo excusa 😅<span class="hr">20:44</span></div>'
          '</div></div></div></div>')
    return ('<div class="sl dark" style="left:3240px;background:#141B2D;color:#fff">' + top(4, True) +
            '<div class="paso" style="background:#8FD0A6;color:#141B2D"><b>3</b>Paso tres</div>'
            '<h2>Mándala por <span style="color:#8FD0A6">WhatsApp</span></h2>'
            '<div class="sub">A tu pareja, tu familia o tu amigo secreto.</div>' + ph + '</div>')


def s5():
    rg = '<div class="bt rg">Regálale esto 🎁</div>'
    ph = (f'<div class="ph" style="left:260px;top:560px;transform:rotate(-4deg)"><div class="scr">{SB}'
          f'<div class="wh">{WLOGO}<span class="pill">Ofertas</span></div>'
          '<div class="lh"><h3>🎁 La lista de deseos de Cami</h3><p>Todas son <b>ofertas reales</b>, verificadas con su historial de 90 días. Así que no hay excusa 😉</p></div>'
          + "".join(row(e, b, n, p, a, '<span class="tg">Pillé</span>' + rg) for e, b, n, p, a, _ in [PROD[0], PROD[2]]) +
          '</div></div>')
    return ('<div class="sl" style="left:4320px;background:#FCC9D8;color:#141B2D">' + top(5) +
            '<div class="paso"><b>4</b>Paso cuatro</div>'
            '<h2>Le llega tu lista. Solo le queda <span style="color:#E0245E">regalar.</span></h2>'
            '<div class="sub">Con el link directo a cada oferta.</div>' + ph + '</div>')


def s6():
    t = [("#BFE8CE", "🔓", "Sin cuenta", "Ni contraseña. Tu lista se guarda en tu celular."),
         ("#FFDDA8", "✅", "Solo ofertas reales", "Cada una revisada con 90 días de historial de precios."),
         ("#FCC9D8", "🔗", "Un solo link", "Por WhatsApp, Instagram o donde quieras."),
         ("#DCE4F7", "🎁", "Regalo seguro", "Le das justo en el gusto, y a buen precio.")]
    tiles = "".join(f'<div class="tile" style="background:{b}"><div class="ic">{i}</div><div><b>{x}</b><span>{y}</span></div></div>' for b, i, x, y in t)
    return ('<div class="sl" style="left:5400px;background:#F6F7F9;color:#141B2D">' + top(6) +
            '<h2 style="margin-top:70px">¿Por qué te va a servir?</h2>'
            f'<div style="margin-top:56px;display:flex;flex-direction:column;gap:24px;position:relative;z-index:3">{tiles}</div></div>')


def s7():
    return ('<div class="sl dark" style="left:6480px;background:#E0245E;color:#fff">' + top(7, True) +
            '<div style="position:absolute;right:-120px;top:300px;font-size:760px;line-height:1;color:rgba(255,255,255,.13);z-index:1">♥</div>'
            '<h2 style="margin-top:250px;font-size:120px">Así que no hay <span style="color:#141B2D">excusa.</span></h2>'
            '<div style="margin-top:80px;display:flex;flex-direction:column;gap:22px;position:relative;z-index:3">'
            '<div style="font-size:44px;font-weight:900;background:#fff;color:#141B2D;padding:28px 36px;border-radius:28px">Arma la tuya: <span style="color:#E0245E">link en la bio</span></div>'
            '<div style="font-size:38px;white-space:nowrap;font-weight:900;background:#141B2D;padding:30px 36px;border-radius:28px">Etiqueta a quien te tiene que regalar 👇</div>'
            '</div><div style="position:absolute;left:84px;bottom:80px;font-size:34px;font-weight:800;opacity:.85;z-index:3">lapille.cl · t.me/lapillecl</div></div>')


def deco():
    # Camino punteado que recorre los pasos y corazones que cruzan entre láminas.
    path = ('<svg class="path" width="%d" height="%d" style="z-index:1"><path d="M 900 1240 C 1300 1300, 1500 520, 2160 470 '
            'S 2900 1320, 3240 1120 S 3950 1300, 4320 600 S 5100 1320, 5400 1260" fill="none" stroke="#E0245E" stroke-width="10" '
            'stroke-dasharray="4 26" stroke-linecap="round" opacity=".9"/></svg>') % (W * N, H)
    hs = [(1040, 1160, 120, -14), (2125, 600, 90, 12), (3200, 640, 80, -10), (4290, 1180, 110, 14), (5360, 190, 80, -8), (6430, 980, 120, 10)]
    hearts = "".join(f'<div class="fl" style="left:{x}px;top:{y}px;font-size:{s}px;transform:rotate({r}deg)">💖</div>' for x, y, s, r in hs)
    spark = "".join(f'<div class="fl" style="left:{x}px;top:{y}px;font-size:{s}px">✨</div>' for x, y, s in
                    [(980, 160, 64), (2050, 1250, 56), (3140, 1260, 60), (4230, 200, 56), (6380, 230, 64)])
    return path + hearts + spark


def html():
    return f'<!doctype html><html><head><meta charset="utf-8">{CSS}</head><body>' + s1() + s2() + s3() + s4() + s5() + s6() + s7() + deco() + '</body></html>'


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "posts"
    chrome = sys.argv[2] if len(sys.argv) > 2 else None
    os.makedirs(out, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        pg = b.new_page(viewport={"width": W * N, "height": H})
        pg.set_content(html(), wait_until="load")
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(out, "F3-panorama.png"))
        for i in range(N):
            pg.screenshot(path=os.path.join(out, f"F3-lista-de-deseos-{i + 1}.png"), clip={"x": i * W, "y": 0, "width": W, "height": H})
        b.close()


if __name__ == "__main__":
    main()
