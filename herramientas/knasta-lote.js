/* La Pillé · análisis de precios en lote desde Knasta.
 *
 * Cargar sin caché (en una pestaña de knasta.cl):
 *   (0, eval)(await (await fetch("https://api.github.com/repos/lapillecl/lapillecl.github.io/contents/herramientas/knasta-lote.js", {headers: {Accept: "application/vnd.github.raw"}})).text())
 * Uso (pegar este archivo completo en la consola, o con javascript_tool, estando en una pestaña de knasta.cl):
 *   LP.recolectar()                  -> URLs de productos /detail/ de la página abierta (listado, búsqueda, categoría)
 *   await LP.analizar(urls)          -> lee el historial de cada producto (pausa de 1,2 s entre consultas) y calcula
 *   await LP.analizar(LP.recolectar())
 *   LP.prueba()                      -> muestra la estructura de datos del primer producto, para ajustar si Knasta cambia
 *   LP.resultados / LP.resumen()     -> lo último analizado
 *   LP.exportar()                    -> líneas JSON para el historial propio (herramientas/historial/knasta-AAAA-MM.jsonl)
 *
 * Reglas (las mismas del doc del proyecto):
 *   habitual = mediana de los últimos 90 días; minimoPrevio = el más bajo antes de la baja actual.
 *   "compra" (Pillé): hoy <= minimoPrevio * 1.03 y ahorro real >= 20% (>= 15% si cuesta más de $100.000)
 *   "buen-precio": ahorro real >= 10%
 *   "espera": ahorro real < 10% y estuvo al menos 15% más barato en los 90 días (solo Mercado Libre)
 *   "descartar": menos de 30 días de historial, menos de $5.000 o sin datos
 * El resultado es una propuesta: los finalistas se revisan a mano (vendedor, modelo/variante, foto) antes de publicar.
 */
(function () {
  "use strict";
  var PAUSA_MS = 1200, MAX = 150;

  function dormir(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function num(v) { var n = typeof v === "string" ? Number(v.replace(/[^\d.]/g, "")) : Number(v); return isFinite(n) && n > 0 ? n : null; }
  function mediana(a) { var s = a.slice().sort(function (x, y) { return x - y; }); var m = Math.floor(s.length / 2); return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; }
  function primero(o, claves) { for (var i = 0; i < claves.length; i++) { if (o && o[claves[i]] != null && o[claves[i]] !== "") return o[claves[i]]; } return null; }

  function buscarProducto(nd) {
    var pp = nd && nd.props && nd.props.pageProps;
    if (!pp) return null;
    if (pp.initialData && pp.initialData.product) return pp.initialData.product;
    if (pp.product) return pp.product;
    for (var k in pp) { if (pp[k] && typeof pp[k] === "object" && (pp[k].dprices || pp[k].prices)) return pp[k]; }
    return null;
  }

  function serie(p) {
    var raw = p.dprices || p.prices || p.history || [];
    if (!Array.isArray(raw)) raw = Object.keys(raw).sort().map(function (k) { return raw[k]; });
    return raw.map(function (x) {
      if (typeof x === "number" || typeof x === "string") return num(x);
      if (Array.isArray(x)) return num(x[1] != null ? x[1] : x[0]);
      return num(primero(x, ["price", "p", "value", "v", "precio", "y", "min"]));
    }).filter(function (x) { return x != null; }).slice(-90);
  }

  // Knasta entrega su propio link de redirección con parámetros de seguimiento: nos quedamos con la URL de la tienda, sin parámetros.
  function linkLimpio(u) {
    try {
      var x = new URL(u, "https://knasta.cl");
      var real = x.searchParams.get("partner_url");
      if (real) x = new URL(real);
      if (/knasta\.cl$/.test(x.hostname)) return "";
      if (/creators\.falabella\.com$/.test(x.hostname)) return "";  // es el link de afiliado de Knasta: nunca usarlo
      return x.origin + x.pathname;
    } catch (e) { return ""; }
  }

  function clasificar(r) {
    if (!r.hoy || r.dias < 30 || r.minimoPrevio == null) return "descartar";
    if (r.hoy < 5000) return "descartar";
    var umbral = r.hoy > 100000 ? 15 : 20;
    if (r.hoy <= r.minimoPrevio * 1.03 && r.ahorroPct >= umbral) return "compra";
    if (r.ahorroPct >= 10) return "buen-precio";
    if (r.minimo90 <= r.hoy * 0.85) return r.tienda === "mercadolibre" ? "espera" : "descartar";
    return "descartar";
  }

  function analizarDatos(url, nd) {
    var p = buscarProducto(nd);
    if (!p) return { url: url, veredicto: "descartar", error: "sin datos de producto" };
    var s = serie(p);
    var hoy = num(primero(p, ["current_price", "price", "currentPrice", "precio", "last_price"])) || s[s.length - 1] || null;
    var m = url.match(/\/detail\/([^/]+)\/([^/?#]+)/) || [];
    var r = {
      url: url, tienda: (m[1] || "").toLowerCase(), knastaId: m[2] || "",
      nombre: primero(p, ["title", "name", "nombre"]) || "",
      marca: primero(p, ["brand", "marca"]) || "",
      categoria: primero(p, ["category_name", "category", "categoria"]) || "",
      foto: primero(p, ["image", "img", "image_url", "picture"]) || ((p.images || [])[0] || ""),
      linkTienda: linkLimpio(primero(p, ["url", "link", "product_url", "retail_url"]) || "") ||
        ((m[1] || "").toLowerCase() === "falabella" && m[2] ? "https://www.falabella.com/falabella-cl/product/" + m[2] : ""),
      estadoKnasta: (p.price_state && p.price_state.state) || "",
      calidadKnasta: (p.price_state && p.price_state.quality) || "",
      rating: p.rating_average || null, opiniones: p.rating_total || null,
      dias: s.length, hoy: hoy
    };
    if (typeof r.foto === "object" && r.foto) r.foto = primero(r.foto, ["url", "src"]) || "";
    if (typeof r.categoria === "object" && r.categoria) r.categoria = primero(r.categoria, ["name", "title"]) || "";
    // Sin stock: Knasta deja el precio de hoy vacío (null) cuando el producto no está disponible.
    var crudo = p.dprices || p.prices || [];
    var ultimoCrudo = Array.isArray(crudo) && crudo.length ? crudo[crudo.length - 1] : null;
    var ultimoPrecio = ultimoCrudo && typeof ultimoCrudo === "object" ? ultimoCrudo.price : ultimoCrudo;
    if (p.current_price === null || (ultimoCrudo !== null && (ultimoPrecio === null || ultimoPrecio === undefined))) {
      return Object.assign(r, { veredicto: "descartar", sinStock: true, error: "sin stock" });
    }
    if (!s.length || !hoy) return Object.assign(r, { veredicto: "descartar", error: "sin historial" });
    // inicio del precio actual: días finales con el mismo precio de hoy (±0,5%)
    var i = s.length;
    while (i > 0 && Math.abs(s[i - 1] - hoy) <= hoy * 0.005) i--;
    var antes = s.slice(0, i);
    r.habitual = Math.round(mediana(s));
    r.minimo90 = Math.min.apply(null, s);
    r.minimoPrevio = antes.length ? Math.min.apply(null, antes) : null;
    r.diasEnEstePrecio = s.length - i;
    r.ahorro = r.habitual - hoy;
    r.ahorroPct = Math.round((r.ahorro / r.habitual) * 1000) / 10;
    r.nuevoMinimo = r.minimoPrevio != null && hoy < r.minimoPrevio;
    r.veredicto = clasificar(r);
    return r;
  }

  async function leer(url) {
    var res = await fetch(url, { credentials: "same-origin" });
    if (!res.ok) throw new Error("HTTP " + res.status);
    var html = await res.text();
    var m = html.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/);
    if (!m) throw new Error("sin __NEXT_DATA__");
    return JSON.parse(m[1]);
  }

  var LP = window.LP = {
    resultados: [],
    recolectar: function () {
      var vistos = {};
      return Array.prototype.slice.call(document.querySelectorAll('a[href*="/detail/"]')).map(function (a) {
        return a.href.split("?")[0].split("#")[0];
      }).filter(function (u) {
        if (!/\/detail\/(mercadolibre|falabella)\//.test(u) || vistos[u]) return false;  // solo tiendas con afiliado
        vistos[u] = 1; return true;
      });
    },
    analizar: async function (urls) {
      urls = (urls || []).slice(0, MAX);
      var out = [];
      for (var i = 0; i < urls.length; i++) {
        try { out.push(analizarDatos(urls[i], await leer(urls[i]))); }
        catch (e) { out.push({ url: urls[i], veredicto: "descartar", error: String(e.message || e) }); }
        if (i < urls.length - 1) await dormir(PAUSA_MS);
      }
      var orden = { "compra": 0, "buen-precio": 1, "espera": 2, "descartar": 3 };
      out.sort(function (a, b) { return (orden[a.veredicto] - orden[b.veredicto]) || ((b.ahorroPct || 0) - (a.ahorroPct || 0)); });
      LP.resultados = out;
      return LP.resumen();
    },
    resumen: function () {
      var c = {};
      LP.resultados.forEach(function (r) { c[r.veredicto] = (c[r.veredicto] || 0) + 1; });
      return {
        conteo: c,
        errores: LP.resultados.filter(function (r) { return r.error; }).length,
        finalistas: LP.resultados.filter(function (r) { return r.veredicto !== "descartar"; }).map(function (r) {
          return { veredicto: r.veredicto, nombre: r.nombre, tienda: r.tienda, rating: r.rating, opiniones: r.opiniones, estadoKnasta: r.estadoKnasta, hoy: r.hoy, minimoPrevio: r.minimoPrevio, habitual: r.habitual, ahorroPct: r.ahorroPct, dias: r.dias, categoria: r.categoria, url: r.url, linkTienda: r.linkTienda, foto: r.foto };
        })
      };
    },
    // Historial propio: líneas JSON (una por producto analizado) para agregar a herramientas/historial/knasta-AAAA-MM.jsonl
    exportar: function () {
      var hoy = new Date().toISOString().slice(0, 10);
      return LP.resultados.filter(function (r) { return r.hoy || r.sinStock; }).map(function (r) {
        return JSON.stringify({ fecha: hoy, tienda: r.tienda, knastaId: r.knastaId, sinStock: !!r.sinStock, nombre: r.nombre, categoria: r.categoria, hoy: r.hoy,
          habitual: r.habitual, minimoPrevio: r.minimoPrevio, minimo90: r.minimo90, ahorroPct: r.ahorroPct, dias: r.dias, veredicto: r.veredicto, estadoKnasta: r.estadoKnasta });
      }).join("\n");
    },
    prueba: async function (url) {
      url = url || LP.recolectar()[0] || location.href;
      var nd = await leer(url), p = buscarProducto(nd);
      return { url: url, clavesPageProps: Object.keys((nd.props || {}).pageProps || {}), clavesProducto: p ? Object.keys(p) : null, muestraSerie: p ? JSON.stringify(p.dprices || p.prices || null).slice(0, 300) : null, analisis: analizarDatos(url, nd) };
    }
  };
  return "LP listo: LP.recolectar(), LP.analizar(urls), LP.prueba()";
})();
