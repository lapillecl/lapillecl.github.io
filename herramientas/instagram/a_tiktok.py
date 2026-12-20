"""Versión TikTok (9:16, 1080x1920) de los carruseles panorámicos (f3_lista, n1_compro_o_espero, nov1_tarjetas...).
Renderiza las mismas láminas más altas (los celulares se ven completos), sin la línea punteada ni los emojis flotantes
(en TikTok se ve una lámina a la vez), y deja 150 px arriba libres para la barra de TikTok.
Uso: python herramientas/instagram/a_tiktok.py <modulo> <carpeta_salida> <prefijo> [ruta_chrome]
     ej.: python herramientas/instagram/a_tiktok.py nov1_tarjetas salida NOV1
"""
import importlib, os, sys
from playwright.sync_api import sync_playwright
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ALTO, ARRIBA = 1920, 150
LAMINA = ALTO - ARRIBA


def main():
    mod, out, pref = sys.argv[1], sys.argv[2], sys.argv[3]
    chrome = sys.argv[4] if len(sys.argv) > 4 else None
    m = importlib.import_module(mod)
    html = m.html().replace("height:1350px", f"height:{LAMINA}px")
    html = html.replace(f"height:{m.H}px;overflow:hidden;font-family", f"height:{LAMINA}px;overflow:hidden;font-family")
    html = html.replace("</head>", "<style>.path,.fl{display:none}</style></head>", 1)
    os.makedirs(out, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        pg = b.new_page(viewport={"width": m.W * m.N, "height": LAMINA})
        pg.set_content(html, wait_until="load")
        pg.wait_for_timeout(400)
        for i in range(m.N):
            tmp = os.path.join(out, f"_tmp{i}.png")
            pg.screenshot(path=tmp, clip={"x": i * m.W, "y": 0, "width": m.W, "height": LAMINA})
            im = Image.open(tmp).convert("RGB")
            lienzo = Image.new("RGB", (m.W, ALTO))
            lienzo.paste(im.crop((0, 0, m.W, 1)).resize((m.W, ARRIBA)), (0, 0))
            lienzo.paste(im, (0, ARRIBA))
            lienzo.save(os.path.join(out, f"{pref}-tiktok-{i + 1}.jpg"), "JPEG", quality=92)
            os.remove(tmp)
        b.close()


if __name__ == "__main__":
    main()
