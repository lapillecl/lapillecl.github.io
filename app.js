(function () {
  "use strict";
  var CFG = window.LAPILLE || {};
  var CATS = ["Niños y juguetes", "Moda y accesorios", "Calzado", "Belleza y perfumes", "Deporte y aire libre", "Hogar y cocina", "Tecnología y gamer"];
  var PRECIOS = [
    { id: "p1", label: "Bajo $20 mil", min: 0, max: 19999 },
    { id: "p2", label: "$20 – 50 mil", min: 20000, max: 50000 },
    { id: "p3", label: "$50 – 100 mil", min: 50001, max: 100000 },
    { id: "p4", label: "Más de $100 mil", min: 100001, max: Infinity }
  ];
  var state = { cat: "", precio: "", orden: "recomendadas", q: "", coleccion: "", solo: false, pago: "" };
  var deals = [], traps = [];
  var $ = function (id) { return document.getElementById(id); };

  // ---------- Lista de deseos (sin cuentas: se guarda en el navegador y se comparte por link) ----------
  var LKEY = "lapille_lista";
  function getLista() { try { var v = JSON.parse(localStorage.getItem(LKEY) || "[]"); return Array.isArray(v) ? v : []; } catch (e) { return []; } }
  function setLista(v) { try { localStorage.setItem(LKEY, JSON.stringify(v.slice(0, 40))); } catch (e) {} }
  function enLista(id) { return getLista().indexOf(id) >= 0; }
  var ICON_HEART = '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M12 20s-7-4.4-9.2-8.6C1.3 8.3 3.2 5 6.5 5c2 0 3.3 1.1 4.1 2.3h2.8C14.2 6.1 15.5 5 17.5 5c3.3 0 5.2 3.3 3.7 6.4C19 15.6 12 20 12 20z"/></svg>';
  function toast(msg) {
    var el = $("toast"); if (!el) { el = document.createElement("div"); el.id = "toast"; el.className = "toast"; el.setAttribute("role", "status"); document.body.appendChild(el); }
    el.textContent = msg; el.classList.add("on"); clearTimeout(el._t); el._t = setTimeout(function () { el.classList.remove("on"); }, 2200);
  }
  function pillLista() {
    var n = getLista().length;
    document.querySelectorAll("[data-lista-n]").forEach(function (el) { el.textContent = n; });
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function safeUrl(u) { return /^https:\/\//i.test(String(u || "")) ? String(u) : ""; }
  function fmt(n) { return "$" + Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, "."); }
  function norm(s) { return String(s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); }
  function hace(iso) {
    var t = Date.parse(iso); if (isNaN(t)) return "";
    var m = Math.max(1, Math.round((Date.now() - t) / 60000));
    if (m < 60) return "hace " + m + " min";
    var h = Math.round(m / 60); if (h < 24) return "hace " + h + " h";
    var d = Math.round(h / 24); return "hace " + d + (d === 1 ? " día" : " días");
  }
  function fecha(iso) {
    var t = Date.parse(iso); if (isNaN(t)) return "";
    return new Date(t).toLocaleDateString("es-CL", { day: "numeric", month: "short" }).replace(".", "");
  }
  function pos(o) {
    var p = o.habitual > o.minimo ? (o.precio - o.minimo) / (o.habitual - o.minimo) : 1;
    return Math.max(0, Math.min(1, p));
  }
  function dotLeft(o) { return Math.max(4, Math.min(96, Math.round(pos(o) * 100))) + "%"; }

  // Medición sin cookies (GoatCounter). Solo se activa si config.js trae el código.
  var medir = function () {};
  function iniciarMedicion() {
    var code = String(CFG.analitica || "").replace(/[^a-z0-9-]/gi, "");
    if (!code) return;
    window.goatcounter = { no_onload: false };
    var s = document.createElement("script");
    s.async = true; s.src = "https://gc.zgo.at/count.js";
    s.setAttribute("data-goatcounter", "https://" + code + ".goatcounter.com/count");
    document.head.appendChild(s);
    medir = function (path, title) {
      try { if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: path.slice(0, 200), title: String(title || path).slice(0, 200), event: true }); } catch (e) {}
    };
  }
  function slug(s) { return norm(s).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60); }

  function prep(raw) {
    var now = Date.now();
    return raw.map(function (r, i) {
      var o = {
        id: String(r.id || i + 1).replace(/[^\w-]/g, ""),
        nombre: r.nombre, categoria: r.categoria, precio: +r.precio, minimo: +r.minimo, habitual: +r.habitual,
        fechaMinimo: r.fechaMinimo, veredicto: r.veredicto === "espera" ? "espera" : (/^(buen|ok)/.test(String(r.veredicto || "")) ? "buen" : "compra"),
        porque: r.porque || "", link: safeUrl(r.link), foto: safeUrl(r.foto), verificado: r.verificado,
        vence: r.vence, pedidos: +r.pedidos || 0, objetivo: +r.objetivo || 0, colecciones: r.colecciones || [],
        extra: r.extra && +r.extra.precio > 0 && +r.extra.precio < +r.precio ? { precio: +r.extra.precio, texto: String(r.extra.texto || "") } : null,
        pagos: (Array.isArray(r.pagos) ? r.pagos : []).filter(function (p) { return p && p.medio && p.texto; }).slice(0, 4).map(function (p) {
          return { medio: String(p.medio).slice(0, 30), texto: String(p.texto).slice(0, 120), precio: +p.precio > 0 && +p.precio < +r.precio ? +p.precio : 0 };
        })
      };
      if (!o.pagos.length && o.extra && /cmr/i.test(o.extra.texto)) o.pagos = [{ medio: "CMR", texto: o.extra.texto, precio: o.extra.precio }];
      o.ahorro = o.habitual - o.precio;
      o.horas = (now - (Date.parse(o.verificado) || now)) / 3600000;
      o.score = 0.5 * (1 - pos(o)) + 0.3 * Math.min(1, (o.ahorro / o.habitual) * 2) + 0.2 * Math.exp(-o.horas / 24);
      if (o.veredicto === "buen") { o.score -= 0.5; o.tag = ["Buen precio", "tag-ok"]; }
      else o.tag = ["🔥 Pillé", "tag-pille"];
      if (!o.porque && o.veredicto === "buen") {
        o.porque = "Está " + fmt(Math.max(0, o.precio - o.minimo)) + " sobre su mínimo de 90 días. Si lo necesitas, es buen momento; si no te urge, puede bajar más.";
      }
      if (!o.porque) {
        o.porque = o.precio <= o.minimo ? "El precio más bajo que hemos visto en 90 días."
          : "A " + fmt(o.precio - o.minimo) + " del mínimo de 90 días.";
      }
      return o;
    }).filter(function (o) {
      var v = Date.parse(o.vence);
      return o.nombre && o.link && o.precio > 0 && o.habitual > 0 && o.minimo > 0 && (isNaN(v) || v > now);
    });
  }

  var ICON_CHECK = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l4 4 10-10"/></svg>';
  var ICON_CLOCK = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
  var ICON_OUT = '<svg aria-hidden="true" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4h6v6"/><path d="M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>';
  var ICON_THUMB = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="M7 11v9H4v-9z"/><path d="M7 11l4-7a2 2 0 0 1 3 2l-1 4h5a2 2 0 0 1 2 2.3l-1.2 6A2 2 0 0 1 16.8 20H7"/></svg>';
  var ICON_SHARE = '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7"/><path d="M12 3v12"/><path d="M7 8l5-5 5 5"/></svg>';

  function thermo(o) {
    var label = "Precio de hoy " + fmt(o.precio) + ". Mínimo de 90 días " + fmt(o.minimo) + ". Precio habitual " + fmt(o.habitual) + ".";
    return '<div class="thermo" role="img" aria-label="' + esc(label) + '"><div class="thermo-bar"><span class="thermo-dot" style="left:' + dotLeft(o) + '"></span></div>' +
      '<div class="thermo-labels"><span>' + (o.precio < o.minimo ? 'Mín. anterior ' : 'Mín. 90 días ') + fmt(o.minimo) + '</span><span>Habitual ' + fmt(o.habitual) + '</span></div></div>';
  }
  function img(o, cls) {
    return o.foto ? '<img src="' + esc(o.foto) + '" alt="' + esc(o.nombre) + '" loading="lazy" referrerpolicy="no-referrer" data-ph="' + esc(o.categoria || "Producto") + '">' : '<span class="ph">' + esc(o.categoria || "Producto") + '</span>';
  }
  function shareHref(o) {
    var url = location.origin + "/o/" + o.id + ".html";  // página con vista previa (foto y precio) al compartir
    return "https://wa.me/?text=" + encodeURIComponent("Mira esta pillá: " + o.nombre + " a " + fmt(o.precio) + " " + url);
  }
  function why(o) {
    return '<details><summary>¿Por qué este veredicto?</summary><div>Mínimo de 90 días: ' + fmt(o.minimo) +
      (o.fechaMinimo ? " (" + esc(fecha(o.fechaMinimo) || o.fechaMinimo) + ")" : "") + ". Precio habitual: " + fmt(o.habitual) +
      ". Revisado a mano en el historial público de precios. <a href=\"#pedidos\">¿Ya no está a este precio? Avísanos</a></div></details>";
  }

  function extraTxt(o) {
    if (!o.extra) return "";
    var ahorro = o.precio - o.extra.precio;
    return '<div class="extra"><span>' + (/tarjeta/i.test(o.extra.texto) ? "💳" : "🎟️") + ' Queda en <b>' + fmt(o.extra.precio) + '</b></span>' +
      '<small>' + esc(o.extra.texto) + (ahorro > 0 ? " · " + fmt(ahorro) + " menos" : "") + '</small></div>';
  }
  function pagosTxt(o) {
    var otros = o.pagos.filter(function (p) { return !(o.extra && p.precio === o.extra.precio); });
    if (!otros.length) return "";
    return '<div class="pagos">' + otros.map(function (p) {
      return '<span class="pago" title="' + esc(p.texto) + '">' + (p.medio === "Cupón" ? "🎟️ " : "💳 ") +
        (p.precio ? fmt(p.precio) + " con " : "") + esc(p.medio) + (p.precio ? "" : " · ver condiciones") + "</span>";
    }).join("") + "</div>";
  }
  function cuponBadge(o) {
    if (!o.extra) return "";
    return '<span class="cupon-badge">' + (/tarjeta/i.test(o.extra.texto) ? "💳 Precio con tarjeta" : "🎟️ Con cupón") + '</span>';
  }
  function card(o) {
    return '<article class="card" id="o-' + o.id + '">' +
      '<div class="card-img">' + img(o) + '<span class="tag ' + o.tag[1] + '">' + esc(o.tag[0]) + '</span>' + cuponBadge(o) +
        '<button type="button" class="wish" data-wish="' + esc(o.id) + '" aria-pressed="' + enLista(o.id) + '" aria-label="Agregar a mi lista de deseos" title="Lo quiero">' + ICON_HEART + '</button></div>' +
      '<div class="card-body">' +
        '<div class="head"><div class="meta"><b>' + esc(o.categoria) + '</b><span>' + (o.verificado ? "Verificado " + hace(o.verificado) : "") + '</span></div>' +
        '<h3 class="name">' + esc(o.nombre) + '</h3>' +
        '<div><div class="price-row"><span class="price">' + fmt(o.precio) + '</span>' + (o.habitual > o.precio ? '<span class="habitual">' + fmt(o.habitual) + '</span>' : '') + '</div><div class="save">' + (o.ahorro > 0 ? "Ahorras " + fmt(o.ahorro) + " vs. su precio habitual" : "Está en su precio habitual") + '</div>' + extraTxt(o) + pagosTxt(o) + '</div></div>' +
        thermo(o) +
        (o.veredicto === "buen"
          ? '<div class="verdict v-ok">' + ICON_THUMB + '<span><strong>Buen precio.</strong> ' + esc(o.porque) + '</span></div>'
          : '<div class="verdict v-buy">' + ICON_CHECK + '<span><strong>Compra.</strong> ' + esc(o.porque) + '</span></div>') +
        (o.pedidos > 1 ? '<span class="pill">Lo pidieron ' + o.pedidos + ' personas</span>' : "") +
        '<div class="actions"><a class="btn ' + (o.veredicto === "buen" ? "btn-ink" : "btn-accent") + '" href="' + esc(o.link) + '" target="_blank" rel="sponsored noopener">Ver oferta ' + ICON_OUT + '</a>' +
        '<a class="icon-btn" href="' + esc(shareHref(o)) + '" target="_blank" rel="noopener" aria-label="Compartir por WhatsApp" title="Compartir por WhatsApp">' + ICON_SHARE + '</a></div>' +
        why(o) +
      '</div></article>';
  }
  function trap(o) {
    var donde = o.precio <= o.habitual * 1.02 ? "Hoy está a su precio habitual" : "Hoy está sobre su precio habitual";
    return '<article class="trap" id="o-' + o.id + '">' +
      '<div class="trap-top"><div class="trap-img">' + img(o) + '</div><div class="trap-info">' +
      '<h3 class="name">' + esc(o.nombre) + '</h3><div class="row-wrap"><span class="price">' + fmt(o.precio) + '</span></div>' +
      '<span class="trap-hoy">' + donde + '</span></div></div>' +
      (o.objetivo ? '<div class="objetivo"><span>Cómpralo bajo</span><b>' + fmt(o.objetivo) + '</b></div>' : "") + thermo(o) +
      '<div class="verdict v-wait">' + ICON_CLOCK + '<span><strong>Espérate.</strong> ' + esc(o.porque) + '</span></div>' +
      '<a class="btn btn-line" href="' + esc(o.link) + '" target="_blank" rel="sponsored noopener" data-clic="espera/' + esc(o.id) + '">Si lo necesitas ya, ver en la tienda ' + ICON_OUT + '</a></article>';
  }

  function navidad() {
    var el = document.getElementById("navidad");
    if (!el) return;
    var h = new Date(), hoy = new Date(h.getFullYear(), h.getMonth(), h.getDate());
    var d = Math.round((new Date(h.getFullYear(), 11, 25) - hoy) / 864e5);
    if (h.getMonth() !== 11 || d <= 0) return;
    document.getElementById("nav-dias").textContent = d === 1 ? "Mañana es Navidad" : "Quedan " + d + " días para Navidad";
    el.hidden = false;
  }

  function collections() {
    var list = [];
    var custom = {};
    deals.forEach(function (o) { o.colecciones.forEach(function (c) { custom[c] = (custom[c] || 0) + 1; }); });
    // Colecciones por intención (las arma la mantención según el producto): nombre corto, etiqueta y color propios
    var ESTILO = {
      "Regalos para ella": ["Regalos", "Para ella", "coll-ella", 1], "Regalos para él": ["Regalos", "Para él", "coll-el", 2],
      "Regalos para niños": ["Regalos", "Para niños", "coll-ninos", 3], "Para el calor": ["Verano", "Para el calor", "coll-calor", 4]
    };
    Object.keys(custom).forEach(function (c) {
      var e = ESTILO[c] || ["Colección", c, "coll-white", 9];
      list.push({ id: "c:" + c, kicker: e[0], name: e[1], cls: e[2], orden: e[3], n: custom[c], test: function (o) { return o.colecciones.indexOf(c) >= 0; } });
    });
    var defs = [
      { id: "regalos", kicker: "Presupuesto", name: "Bajo $20.000", cls: "coll-white", orden: 5, test: function (o) { return o.precio < 20000; } },
      { id: "cupones", kicker: "Ahorro extra", name: "Con cupón o tarjeta", cls: "coll-cupon", orden: 4.5, test: function (o) { return !!o.extra; } },
      { id: "minimos", kicker: "Récord", name: "Mínimos de 90 días", cls: "coll-green", orden: 7, test: function (o) { return o.veredicto === "compra" && o.precio <= o.minimo; } },
      { id: "pedidos", kicker: "Comunidad", name: "Lo pidieron", cls: "coll-blue", orden: 8, test: function (o) { return o.pedidos > 1; } }
    ];
    defs.forEach(function (d) { d.n = deals.filter(d.test).length; if (d.n > 0) list.push(d); });
    list.sort(function (a, b) { return a.orden - b.orden; });
    return list;
  }
  var COLLS = [];

  function renderControls() {
    var present = CATS.filter(function (c) { return deals.some(function (o) { return o.categoria === c; }); });
    $("cats").innerHTML = [""].concat(present).map(function (c) {
      return '<button type="button" class="chip" data-cat="' + esc(c) + '" aria-pressed="' + (state.cat === c) + '">' + (c ? esc(c) : "Todo") + "</button>";
    }).join("");
    var mixto = deals.some(function (o) { return o.veredicto === "buen"; }) && deals.some(function (o) { return o.veredicto === "compra"; });
    $("precios").innerHTML = (mixto ? '<button type="button" class="chip chip-sq chip-pille" data-solo="1" aria-pressed="' + state.solo + '">🔥 Solo Pillé</button>' : "") +
      PRECIOS.map(function (p) {
      return '<button type="button" class="chip chip-sq" data-precio="' + p.id + '" aria-pressed="' + (state.precio === p.id) + '">' + p.label + "</button>";
    }).join("");
    var medios = {};
    deals.forEach(function (o) { o.pagos.forEach(function (p) { medios[p.medio] = (medios[p.medio] || 0) + 1; }); });
    var lista = Object.keys(medios).filter(function (m) { return medios[m] >= 2; }).sort(function (a, b) { return medios[b] - medios[a]; });
    $("pagos-wrap").hidden = !lista.length;
    $("pagos-chips").innerHTML = lista.map(function (m) {
      return '<button type="button" class="chip chip-sq chip-pago" data-pago="' + esc(m) + '" aria-pressed="' + (state.pago === m) + '">' +
        (m === "Cupón" ? "🎟️ " : "💳 ") + esc(m) + ' <small>' + medios[m] + "</small></button>";
    }).join("");
    COLLS = collections();
    navidad();
    $("colecciones-wrap").hidden = COLLS.length === 0;
    $("colecciones").innerHTML = COLLS.map(function (c) {
      return '<button type="button" class="coll ' + c.cls + '" data-coll="' + esc(c.id) + '" aria-pressed="' + (state.coleccion === c.id) + '"><span class="coll-kicker">' + esc(c.kicker || "") + '</span><span class="coll-name">' + esc(c.name) + '</span><span class="coll-count">' + c.n + (c.n === 1 ? " oferta" : " ofertas") + "</span></button>";
    }).join("") + '<a class="coll coll-dark" href="tendencias.html"><span class="coll-kicker">Esta semana</span><span class="coll-name">Lo más buscado</span><span class="coll-count">Con su veredicto</span></a>';
  }

  function visible() {
    var q = norm(state.q).trim();
    var pr = PRECIOS.filter(function (p) { return p.id === state.precio; })[0];
    var coll = COLLS.filter(function (c) { return c.id === state.coleccion; })[0];
    var list = deals.filter(function (o) {
      if (state.solo && o.veredicto !== "compra") return false;
      if (state.cat && o.categoria !== state.cat) return false;
      if (state.pago && !o.pagos.some(function (p) { return p.medio === state.pago; })) return false;
      if (pr && (o.precio < pr.min || o.precio > pr.max)) return false;
      if (coll && !coll.test(o)) return false;
      if (q && norm(o.nombre + " " + o.categoria).indexOf(q) < 0) return false;
      return true;
    });
    var by = {
      recomendadas: function (a, b) { return b.score - a.score; },
      nuevas: function (a, b) { return a.horas - b.horas; },
      ahorro: function (a, b) { return b.ahorro - a.ahorro; },
      precio: function (a, b) { return a.precio - b.precio; }
    }[state.orden];
    return list.sort(by);
  }

  function renderGrid() {
    var list = visible();
    $("grid").innerHTML = list.map(card).join("");
    $("conteo").textContent = deals.length ? (list.length === deals.length ? deals.length + " ofertas vigentes" : list.length + " de " + deals.length + " ofertas") : "";
    var vacio = $("vacio");
    if (!deals.length) {
      vacio.innerHTML = "<strong>Estamos revisando las ofertas de hoy.</strong>Vuelve en un rato" + (CFG.telegram ? ' o <a href="' + esc(CFG.telegram) + '" target="_blank" rel="noopener">únete al canal</a> para recibirlas apenas salgan.' : ".");
      vacio.hidden = false;
    } else if (!list.length && state.q.trim()) {
      // Búsqueda sin resultado: lo decimos claro y lo dejamos anotado (la medición lo registra y la pasada diaria lo revisa).
      var qn = norm(state.q).trim();
      var enEspera = traps.filter(function (o) { return norm(o.nombre + " " + o.categoria).indexOf(qn) >= 0; }).length;
      vacio.innerHTML = '<strong>Hoy no tenemos ofertas de «' + esc(state.q.trim()) + '».</strong>' +
        'Lo anotamos y lo revisamos en la próxima pasada: si aparece a buen precio, va a estar aquí' + (CFG.telegram ? ' y en el canal' : '') + '.' +
        (enEspera ? ' Algo de esto revisamos y por ahora <a href="#nocaigas">conviene esperar</a>.' : '') +
        '<span style="display:flex;gap:8px;flex-wrap:wrap;justify-content:center;margin-top:10px"><button type="button" class="btn btn-line" id="limpiar">Ver todas las ofertas</button>' +
        '<a class="btn btn-line" href="tendencias.html">Lo más buscado esta semana</a>' +
        (CFG.telegram ? '<a class="btn btn-ink" href="' + esc(CFG.telegram) + '" target="_blank" rel="noopener">Recibir ofertas en Telegram</a>' : '') + '</span>';
      vacio.hidden = false;
    } else if (!list.length) {
      vacio.innerHTML = '<strong>No hay ofertas con estos filtros.</strong><button type="button" class="btn btn-line" id="limpiar" style="margin-top:10px">Ver todas</button>';
      vacio.hidden = false;
    } else vacio.hidden = true;
    document.querySelectorAll("#grid img, #trampas img").forEach(function (im) {
      im.addEventListener("error", function () { var s = document.createElement("span"); s.className = "ph"; s.textContent = im.getAttribute("data-ph"); im.replaceWith(s); }, { once: true });
    });
  }

  function renderTraps() {
    $("nocaigas").hidden = traps.length === 0;
    $("trampas").innerHTML = traps.map(trap).join("");
  }

  function bind() {
    document.addEventListener("click", function (e) {
      var out = e.target.closest('a[rel~="sponsored"]');
      if (out) {
        var art = out.closest("[id^='o-']"), id = art ? art.id.slice(2) : "";
        var o = deals.concat(traps).filter(function (x) { return x.id === id; })[0];
        if (o) medir("clic/" + slug(o.categoria) + "/" + o.veredicto + "/" + o.id, o.nombre);
        return;
      }
      var w = e.target.closest("[data-wish]");
      if (w) {
        var wid = w.getAttribute("data-wish"), l = getLista(), i = l.indexOf(wid);
        if (i >= 0) { l.splice(i, 1); toast("Lo sacaste de tu lista"); }
        else { l.push(wid); toast("Agregado a tu lista de deseos 🎁"); medir("lista/agregar/" + wid, "Lista: agregar"); }
        setLista(l); w.setAttribute("aria-pressed", String(i < 0)); pillLista();
        return;
      }
      var b = e.target.closest("[data-cat],[data-precio],[data-coll],[data-solo],[data-pago],#limpiar");
      if (!b) return;
      if (b.id === "limpiar") { state.cat = state.precio = state.coleccion = state.q = state.pago = ""; state.solo = false; $("q").value = ""; }
      else if (b.hasAttribute("data-pago")) { state.pago = state.pago === b.getAttribute("data-pago") ? "" : b.getAttribute("data-pago"); if (state.pago) medir("/filtro/pago/" + slug(state.pago), "Filtro " + state.pago); }
      else if (b.hasAttribute("data-solo")) state.solo = !state.solo;
      else if (b.hasAttribute("data-cat")) state.cat = b.getAttribute("data-cat");
      else if (b.hasAttribute("data-precio")) state.precio = state.precio === b.getAttribute("data-precio") ? "" : b.getAttribute("data-precio");
      else if (b.hasAttribute("data-coll")) { state.coleccion = state.coleccion === b.getAttribute("data-coll") ? "" : b.getAttribute("data-coll"); if (state.coleccion) $("ofertas").scrollIntoView(); }
      renderControls(); renderGrid();
    });
    $("orden").addEventListener("change", function (e) { state.orden = e.target.value; renderGrid(); });
    var t, tm; $("q").addEventListener("input", function (e) {
      clearTimeout(t); clearTimeout(tm);
      t = setTimeout(function () { state.q = e.target.value; renderGrid(); if (state.q) $("ofertas").scrollIntoView({ block: "start" }); }, 200);
      tm = setTimeout(function () {
        var q = slug(e.target.value); if (q.length < 3) return;
        medir((visible().length ? "busqueda/" : "busqueda-sin-resultado/") + q, e.target.value);
      }, 2000);
    });
    var form = $("pedidos");
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var v = $("pedido").value.trim(); if (!v || !CFG.formulario) return;
      window.open(CFG.formulario.replace("{texto}", encodeURIComponent(v)), "_blank", "noopener");
      $("pedido").value = ""; $("pedido-ok").hidden = false;
    });
  }

  function applyConfig() {
    if (CFG.telegram && safeUrl(CFG.telegram)) {
      document.querySelectorAll('[data-needs="telegram"]').forEach(function (el) { el.hidden = false; });
      $("tg-link").href = CFG.telegram;
      var top = document.querySelector(".btn-canal"); top.href = CFG.telegram; top.target = "_blank"; top.rel = "noopener";
    } else {
      document.querySelectorAll('[data-needs="telegram"]').forEach(function (el) { el.hidden = true; });
    }
    $("pedidos").hidden = !(CFG.formulario && safeUrl(CFG.formulario));
  }

  function start(raw) {
    var all = prep(Array.isArray(raw) ? raw : []);
    deals = all.filter(function (o) { return o.veredicto !== "espera"; });
    traps = all.filter(function (o) { return o.veredicto === "espera"; });
    renderControls(); renderGrid(); renderTraps(); pillLista();
    if ($("hero-n") && deals.length) $("hero-n").textContent = deals.length + " ofertas verificadas hoy";
    if (location.hash.indexOf("#o-") === 0) { var el = document.getElementById(location.hash.slice(1)); if (el) el.scrollIntoView(); }
  }

  applyConfig(); iniciarMedicion(); bind();
  fetch((CFG.ofertas || "ofertas.json") + "?v=" + Math.floor(Date.now() / 300000), { cache: "no-store" })
    .then(function (r) { return r.ok ? r.json() : []; })
    .then(start)
    .catch(function () { start([]); });
})();
