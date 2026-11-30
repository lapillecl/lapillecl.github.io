/* La Pillé · revisión de stock y precio directo en las tiendas (sin pasar por los links de afiliado).
 *
 * Falabella: abrir una pestaña en https://www.falabella.com/falabella-cl y cargar este archivo con javascript_tool:
 *   (0, eval)(await (await fetch("https://api.github.com/repos/lapillecl/lapillecl.github.io/contents/herramientas/revisar-tiendas.js?ref=main&t=" + Date.now(), {headers: {Accept: "application/vnd.github.raw"}, cache: "no-store"})).text())
 *   await RT.falabella([["id-oferta", "SKU"], ...])   -> SKU = número de la foto (media.falabella.com/falabellaCL/<SKU>_...) o el último número de la URL
 * Mercado Libre: abrir una pestaña en https://www.mercadolibre.cl y cargar el mismo archivo:
 *   await RT.mercadolibre([["id-oferta", "/ruta-del-producto/p/MLC123..."], ...])   -> ruta de "tiendaUrl" (sin dominio)
 * Devuelve por oferta: estado ("ok", "sacar"), motivo, precio actual y (Falabella) tallas/variantes disponibles.
 * Regla: "sacar" si no se puede comprar, si no existe, o si (productos con tallas) quedan menos del 30% de las tallas.
 * El cambio de precio lo decide quien llama, comparando con el precio publicado.
 */
(function () {
  "use strict";
  function nd(h) { var m = h.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/); return m ? JSON.parse(m[1]).props.pageProps : null; }
  function num(s) { return Number(String(s || "").replace(/[^\d]/g, "")) || null; }
  async function lote(lista, fn, n) { var out = []; for (var i = 0; i < lista.length; i += (n || 5)) { out = out.concat(await Promise.all(lista.slice(i, i + (n || 5)).map(fn))); await new Promise(function (r) { setTimeout(r, 800); }); } return out; }
  var RT = window.RT = {
    falabella: function (lista) {
      return lote(lista, async function (par) {
        var id = par[0], sku = String(par[1]);
        try {
          var r = await fetch("/falabella-cl/search?Ntt=" + sku); var h = await r.text(); var pp = nd(h); var pd = pp && pp.productData;
          if (!pd) return { id: id, estado: "sacar", motivo: "ya no existe en la tienda" };
          var vs = pd.variants || []; var v = vs.filter(function (x) { return String(x.id) === sku; })[0] || vs[0];
          var comprables = vs.filter(function (x) { return x.isPurchaseable; }).length;
          var precios = (v.prices || []).filter(function (p) { return !p.crossed; }).map(function (p) { return num(Array.isArray(p.price) ? p.price[0] : p.price); }).filter(Boolean);
          var precio = precios.length ? Math.min.apply(null, precios) : null;
          var res = { id: id, precio: precio, variantes: comprables + "/" + vs.length, url: r.url };
          if (!v.isPurchaseable) return Object.assign(res, { estado: "sacar", motivo: "sin stock" });
          if (vs.length >= 4 && comprables / vs.length < 0.3) return Object.assign(res, { estado: "sacar", motivo: "quedan pocas tallas (" + comprables + " de " + vs.length + ")" });
          return Object.assign(res, { estado: "ok" });
        } catch (e) { return { id: id, estado: "revisar", motivo: String(e.message || e) }; }
      });
    },
    mercadolibre: function (lista) {
      return lote(lista, async function (par) {
        var id = par[0], ruta = String(par[1]).replace(/^https?:\/\/[^/]+/, "");
        try {
          var r = await fetch(ruta); var h = await r.text(); var t = h.toLowerCase();
          if (r.status === 404) return { id: id, estado: "sacar", motivo: "ya no existe" };
          var pausada = /publicaci[oó]n pausada|publicaci[oó]n finalizada|este producto no est[aá] disponible/.test(t);
          var comprar = /comprar ahora|agregar al carrito/.test(t);
          var precio = num((h.match(/"price":\s*(\d{4,8})/) || [])[1]);
          if (pausada || !comprar) return { id: id, estado: "sacar", motivo: pausada ? "publicación pausada o finalizada" : "sin botón de compra", precio: precio };
          return { id: id, estado: "ok", precio: precio };
        } catch (e) { return { id: id, estado: "revisar", motivo: String(e.message || e) }; }
      });
    }
  };
  return "RT listo: RT.falabella(lista), RT.mercadolibre(lista)";
})();
