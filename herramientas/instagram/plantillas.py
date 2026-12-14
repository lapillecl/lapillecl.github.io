"""Plantillas de marca para historias, Reels y TikTok (1080x1920), para pegar fotos o videos encima.
Cada plantilla sale en dos versiones:
  fondo  -> PNG completo con la ventana marcada (subirlo como historia y pegar la foto con el sticker de foto)
  marco  -> PNG con la ventana transparente (en CapCut, InShot o Canva: video abajo, marco encima)
Uso: python herramientas/instagram/plantillas.py <carpeta_salida> [ruta_chrome]
"""
import os, sys
from playwright.sync_api import sync_playwright

CSS = """<style>*{box-sizing:border-box;margin:0}html,body{background:transparent}
body{width:1080px;height:1920px;overflow:hidden;font-family:Inter,system-ui,sans-serif;position:relative}
.bg{position:absolute;inset:0}
.top{position:absolute;left:80px;right:80px;top:150px;display:flex;justify-content:space-between;align-items:center}
.marca{display:flex;align-items:center;gap:16px;font-size:42px;font-weight:900;letter-spacing:-.03em}
.logo{width:68px;height:68px;border-radius:18px;background:#141B2D;display:flex;align-items:center;justify-content:center}
.logo i{width:40px;height:13px;border-radius:7px;background:#8FD0A6;position:relative;display:block}
.logo i:before{content:"";position:absolute;left:-4px;top:-7px;width:27px;height:27px;border-radius:50%;background:#fff}
.oscuro .logo{background:#22304D}
.kick{display:inline-flex;align-items:center;gap:10px;font-size:30px;font-weight:900;letter-spacing:.06em;text-transform:uppercase;padding:12px 26px;border-radius:999px}
h1{position:absolute;left:80px;right:80px;font-size:104px;line-height:.98;font-weight:900;letter-spacing:-.045em}
.sub{position:absolute;left:80px;right:80px;font-size:38px;line-height:1.3;font-weight:600}
.pie{position:absolute;left:80px;right:80px;font-size:32px;font-weight:800;display:flex;justify-content:space-between;align-items:center}
.etq{position:absolute;font-size:30px;font-weight:900;padding:10px 22px;border-radius:999px}
.fl{position:absolute;line-height:1}
</style>"""

LOGO = '<div class="marca"><span class="logo"><i></i></span>La Pillé</div>'


def ventanas_svg(color, ventanas, radio=48):
    """Fondo de color con huecos (ventanas) recortados: lo que queda transparente en el marco."""
    huecos = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radio}" fill="black"/>' for x, y, w, h in ventanas)
    return (f'<svg class="bg" width="1080" height="1920"><defs><mask id="m"><rect width="1080" height="1920" fill="white"/>{huecos}</mask></defs>'
            f'<rect width="1080" height="1920" fill="{color}" mask="url(#m)"/></svg>')


def relleno(ventanas, color, radio=48, borde=None):
    """Lo que se ve en la ventana en la versión 'fondo' (suave, para que se note dónde va la foto)."""
    b = f' stroke="{borde}" stroke-width="4" stroke-dasharray="18 14"' if borde else ""
    return ('<svg class="bg" width="1080" height="1920">' +
            "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radio}" fill="{color}"{b}/>' for x, y, w, h in ventanas) +
            "</svg>")


# nombre: (color de fondo, oscuro?, ventanas [(x,y,w,h)], relleno de la ventana, HTML encima)
P = {
    "01-pille-del-dia": ("#141B2D", True, [(80, 380, 920, 1060)], "rgba(255,255,255,.10)",
        f'<div class="top" style="color:#fff">{LOGO}<span class="kick" style="background:#E0245E;color:#fff">🔥 Pillé del día</span></div>'
        '<div class="pie" style="top:1490px;color:#C3CAD6">Verificado con su historial de 90 días<span style="color:#8FD0A6">lapille.cl</span></div>'),
    "02-mira-esto": ("#BFE8CE", False, [(60, 330, 960, 1270)], "rgba(20,27,45,.07)",
        f'<div class="top" style="color:#141B2D">{LOGO}<span class="kick" style="background:#141B2D;color:#8FD0A6">▶ Te lo muestro</span></div>'
        '<div class="pie" style="top:1625px;color:#141B2D">Encuéntralo en lapille.cl<span>@lapillecl</span></div>'),
    "03-compro-o-espero": ("#FFDDA8", False, [(110, 640, 860, 700)], "rgba(20,27,45,.07)",
        f'<div class="top" style="color:#141B2D">{LOGO}</div>'
        '<h1 style="top:300px;color:#141B2D">¿Compro o <span style="color:#E0245E">espero?</span></h1>'
        '<div class="sub" style="top:1370px;color:#5C3A10;text-align:center">Vota y mañana te contamos el veredicto 👇</div>'),
    "04-siempre-vs-hoy": ("#141B2D", True, [(80, 400, 920, 520), (80, 1010, 920, 520)], "rgba(255,255,255,.10)",
        f'<div class="top" style="color:#fff">{LOGO}<span class="kick" style="background:#8FD0A6;color:#141B2D">Antes vs. hoy</span></div>'
        '<span class="etq" style="left:110px;top:425px;background:#2B3654;color:#fff">Su precio de siempre</span>'
        '<span class="etq" style="left:110px;top:1035px;background:#E0245E;color:#fff">🔥 Hoy</span>'
        '<div class="pie" style="top:1575px;color:#C3CAD6">Precio revisado con su historial<span style="color:#8FD0A6">lapille.cl</span></div>'),
    "05-lista-de-deseos": ("#E0245E", True, [(80, 470, 920, 1000)], "rgba(255,255,255,.14)",
        f'<div class="top" style="color:#fff">{LOGO}<span class="kick" style="background:#fff;color:#E0245E">♥ Mi lista de deseos</span></div>'
        '<div class="sub" style="top:330px;color:#fff;font-size:46px;font-weight:900">Esto quiero. Son ofertas reales, así que no hay excusa 😉</div>'
        '<div class="pie" style="top:1520px;color:#fff">Arma la tuya en lapille.cl<span>♥</span></div>'),
    "06-detras-de-la-pille": ("#0E1322", True, [(60, 360, 960, 1200)], "rgba(255,255,255,.08)",
        f'<div class="top" style="color:#fff">{LOGO}<span class="kick" style="background:#22304D;color:#8FD0A6">Detrás de La Pillé</span></div>'
        '<div class="pie" style="top:1600px;color:#C3CAD6">Así revisamos cada oferta<span style="color:#8FD0A6">@lapillecl</span></div>'),
    "07-lienzo-marino": ("#141B2D", True, [(40, 290, 1000, 1360)], "rgba(255,255,255,.08)",
        f'<div class="top" style="color:#fff">{LOGO}<span style="font-size:30px;font-weight:800;color:#8FD0A6">lapille.cl</span></div>'),
    "08-lienzo-menta": ("#BFE8CE", False, [(40, 290, 1000, 1360)], "rgba(20,27,45,.06)",
        f'<div class="top" style="color:#141B2D">{LOGO}<span style="font-size:30px;font-weight:800">lapille.cl</span></div>'),
}


def html(nombre, version):
    color, oscuro, vs, rell, encima = P[nombre]
    capas = ventanas_svg(color, vs) + (relleno(vs, rell) if version == "fondo" else "")
    return (f'<!doctype html><html><head><meta charset="utf-8">{CSS}</head><body class="{"oscuro" if oscuro else ""}">'
            f'{capas}{encima}</body></html>')


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "plantillas"
    chrome = sys.argv[2] if len(sys.argv) > 2 else None
    for v in ("fondos", "marcos"):
        os.makedirs(os.path.join(out, v), exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for nombre in P:
            for version, carpeta in (("fondo", "fondos"), ("marco", "marcos")):
                pg.set_content(html(nombre, version), wait_until="load")
                pg.wait_for_timeout(200)
                pg.screenshot(path=os.path.join(out, carpeta, f"{nombre}.png"), omit_background=(version == "marco"))
        b.close()


if __name__ == "__main__":
    main()
