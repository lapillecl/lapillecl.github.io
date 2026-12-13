// Lista de deseos de La Pillé: sin cuentas. "Mi lista" vive en el navegador (localStorage);
// al compartir se arma un link con los productos codificados: lista.html?de=Nombre&p=abc123.def456
(function () {
  "use strict";
  var CFG = window.LAPILLE || {};
  var LKEY = "lapille_lista", NKEY = "lapille_lista_nombre";
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function fmt(n) { return "$" + Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, "."); }
  function safeUrl(u) { return /^https:\/\//i.test(String(u || "")) ? String(u) : ""; }
  function codigo(id) { var h = 5381; for (var i = 0; i < id.length; i++) h = ((h * 33) ^ id.charCodeAt(i)) >>> 0; return ("000000" + h.toString(36)).slice(-6); }
  function getLista() { try { var v = JSON.parse(localStorage.getItem(LKEY) || "[]"); return Array.isArray(v) ? v : []; } catch (e) { return []; } }
  function setLista(v) { try { localStorage.setItem(LKEY, JSON.stringify(v.slice(0, 40))); } catch (e) {} }
  function getNombre() { try { return localStorage.getItem(NKEY) || ""; } catch (e) { return ""; } }
  function setNombre(v) { try { localStorage.setItem(NKEY, v); } catch (e) {} }

  var medir = function () {};
  (function () {
    var code = String(CFG.analitica || "").replace(/[^a-z0-9-]/gi, ""); if (!code) return;
    var s = document.createElement("script"); s.async = true; s.src = "https://gc.zgo.at/count.js";
    s.setAttribute("data-goatcounter", "https://" + code + ".goatcounter.com/count"); document.head.appendChild(s);
    medir = function (path, title) { try { if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: path.slice(0, 200), title: title || path, event: true }); } catch (e) {} };
  })();

  var params = new URLSearchParams(location.search);
  var compartida = params.has("p");
  var de = (params.get("de") || "").slice(0, 30);
  var ahora = Date.now();

  function tarjeta(o, propia) {
    if (!o.vigente) {
      return '<article class="card terminada"><div class="card-img">' + (o.foto ? '<img src="' + esc(o.foto) + '" alt="" loading="lazy" referrerpolicy="no-referrer">' : '<span class="ph">Producto</span>') +
        '</div><div class="card-body"><h3 class="name">' + esc(o.nombre || "Producto") + '</h3><p class="save">Esta oferta terminó. Si vuelve a bajar, va a estar en La Pillé.</p>' +
        (propia ? '<button type="button" class="quitar" data-quitar="' + esc(o.id) + '">Quitar de mi lista</button>' : "") + '</div></article>';
    }
    var compra = !/^(buen|ok)/.test(String(o.veredicto || "")) && o.veredicto !== "espera";
    var ahorro = o.habitual - o.precio;
    var extra = o.extra && +o.extra.precio > 0 && +o.extra.precio < o.precio ? '<div class="extra">🎟️ Queda en <b>' + fmt(o.extra.precio) + '</b> ' + esc(o.extra.texto || "") + '</div>' : "";
    return '<article class="card" id="o-' + esc(o.id) + '"><div class="card-img">' +
      (o.foto ? '<img src="' + esc(o.foto) + '" alt="' + esc(o.nombre) + '" loading="lazy" referrerpolicy="no-referrer">' : '<span class="ph">' + esc(o.categoria || "Producto") + '</span>') +
      '<span class="tag ' + (compra ? "tag-pille" : "tag-ok") + '">' + (compra ? "Pillé" : "Buen precio") + '</span></div>' +
      '<div class="card-body"><div class="head"><div class="meta"><b>' + esc(o.categoria || "") + '</b></div>' +
      '<h3 class="name">' + esc(o.nombre) + '</h3><div><div class="price">' + fmt(o.precio) + '</div><div class="save">' +
      (ahorro > 0 ? "Ahorras " + fmt(ahorro) + " vs. su precio habitual" : "Está en su precio habitual") + '</div>' + extra + '</div></div>' +
      '<div class="actions"><a class="btn btn-accent" href="' + esc(safeUrl(o.link)) + '" target="_blank" rel="sponsored noopener" data-clic="' + esc(o.id) + '">' +
      (propia ? "Ver oferta" : "Regálale esto 🎁") + '</a></div>' +
      (propia ? '<button type="button" class="quitar" data-quitar="' + esc(o.id) + '">Quitar de mi lista</button>' : "") + '</div></article>';
  }

  function linkCompartir(ids) {
    var n = ($("nombre") && $("nombre").value.trim()) || getNombre();
    return location.origin + "/lista.html?" + (n ? "de=" + encodeURIComponent(n.slice(0, 30)) + "&" : "") + "p=" + ids.map(codigo).join(".");
  }

  function pintar(items, propia) {
    var head = $("cabeza"), grid = $("grid"), share = $("compartir"), cta = $("cta");
    if (propia) {
      head.innerHTML = "<h1>🎁 Mi lista de deseos</h1><p>Todas son ofertas reales, verificadas con su historial de precios. Compártela con quien te vaya a regalar.</p>";
      if (!items.length) {
        grid.innerHTML = ""; share.hidden = true;
        cta.innerHTML = "<strong>Todavía no agregas nada.</strong><p>Toca el ❤️ en las ofertas que te gusten y aparecerán aquí.</p><a class=\"btn btn-accent\" href=\"./#ofertas\">Ver ofertas</a>";
        return;
      }
      share.hidden = false;
      $("nombre").value = getNombre();
      cta.innerHTML = '<a class="btn btn-line" href="./#ofertas">Seguir agregando ofertas</a>';
    } else {
      head.innerHTML = "<h1>🎁 " + (de ? "La lista de deseos de " + esc(de) : "Una lista de deseos") + "</h1><p>Todas son <strong>ofertas reales</strong>, verificadas con su historial de precios de 90 días. Así que no hay excusa 😉</p>";
      share.hidden = true;
      cta.innerHTML = "<strong>¿Y tú qué quieres?</strong><p>Marca con ❤️ las ofertas que te gusten y comparte tu propia lista.</p>" +
        '<a class="btn btn-accent" href="./#ofertas">Armar mi lista</a> <button type="button" class="btn btn-line" id="guardar">Guardar esta lista como mía</button>';
    }
    grid.innerHTML = items.map(function (o) { return tarjeta(o, propia); }).join("");
  }

  function iniciar(ofertas, vistas) {
    var porCodigo = {};
    ofertas.forEach(function (o) {
      var v = Date.parse(o.vence);
      o.vigente = !!(o.nombre && safeUrl(o.link) && o.precio > 0 && (isNaN(v) || v > ahora) && o.veredicto !== "espera");
      porCodigo[codigo(String(o.id))] = o;
    });
    function resolver(cod) {
      var o = porCodigo[cod]; if (o && o.vigente) return o;
      var x = o || vistas[cod]; return x ? { id: x.id || cod, nombre: x.nombre || x.n, foto: x.foto || x.f, vigente: false } : null;
    }
    var items;
    if (compartida) {
      items = (params.get("p") || "").split(".").filter(Boolean).slice(0, 40).map(resolver).filter(Boolean);
      medir("lista/abierta", "Lista abierta");
    } else {
      var porId = {}; ofertas.forEach(function (o) { porId[o.id] = o; });
      items = getLista().map(function (id) { return porId[id] && porId[id].vigente ? porId[id] : (resolver(codigo(id)) || { id: id, vigente: false }); });
    }
    DATA = [ofertas, vistas]; ITEMS = items;
    pintar(items, !compartida);
  }
  var DATA = null, ITEMS = [];
  document.addEventListener("click", function (e) {
    var q = e.target.closest("[data-quitar]");
    if (q) { setLista(getLista().filter(function (id) { return id !== q.getAttribute("data-quitar"); })); if (DATA) iniciar(DATA[0], DATA[1]); return; }
    var c = e.target.closest("[data-clic]");
    if (c) { medir((compartida ? "lista-regalo/" : "lista-clic/") + c.getAttribute("data-clic"), "Clic desde lista"); return; }
    if (e.target.id === "guardar") {
      setLista(ITEMS.filter(function (o) { return o.vigente; }).map(function (o) { return o.id; }));
      location.href = "lista.html";
    }
  });

  function vigentesDeLista() { return getLista(); }

  if ($("wa")) $("wa").addEventListener("click", function () {
    var url = linkCompartir(vigentesDeLista());
    setNombre(($("nombre").value || "").trim());
    medir("lista/compartir/whatsapp", "Lista compartida");
    window.open("https://wa.me/?text=" + encodeURIComponent("🎁 Mi lista de deseos en La Pillé: todas son ofertas reales verificadas, así que no tienes excusa 😉 " + url), "_blank", "noopener");
  });
  if ($("copiar")) $("copiar").addEventListener("click", function () {
    var url = linkCompartir(vigentesDeLista());
    setNombre(($("nombre").value || "").trim());
    medir("lista/compartir/copiar", "Lista copiada");
    (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(function () { $("copiar").textContent = "¡Link copiado!"; },
      function () { prompt("Copia este link:", url); });
  });

  var v = "?v=" + Math.floor(Date.now() / 300000);
  Promise.all([
    fetch((CFG.ofertas || "ofertas.json") + v, { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : []; }).catch(function () { return []; }),
    fetch("ofertas-vistas.json" + v, { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })
  ]).then(function (r) { iniciar(Array.isArray(r[0]) ? r[0] : [], r[1] || {}); });
})();
