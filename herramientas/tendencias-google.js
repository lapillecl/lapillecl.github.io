/* La Pillé · estacionalidad con Google Trends (Chile).
 *
 * Uso: en una pestaña de trends.google.com (cualquier página de "Explorar"), cargar con javascript_tool:
 *   (0, eval)(await (await fetch("https://api.github.com/repos/lapillecl/lapillecl.github.io/contents/herramientas/tendencias-google.js?ref=main&t=" + Date.now(), {headers: {Accept: "application/vnd.github.raw"}, cache: "no-store"})).text())
 * Luego:
 *   GT.estacionalidad(["perfume", "lego", ...])   -> corre en segundo plano (pausa 1,5 s por término)
 *   GT.listo / GT.resultado                       -> revisar cada ~20 s hasta que GT.listo sea true
 *   GT.tabla()                                    -> texto resumido para decidir prioridades
 * Índice: 100 = promedio del año. 200 = el doble de búsquedas que un mes normal. "vsAnio" compara las últimas
 * 4 semanas con las mismas 4 semanas del año pasado (>1 = se busca más que el año pasado).
 */
(function () {
  "use strict";
  var MESES = { ene: 0, feb: 1, mar: 2, abr: 3, may: 4, jun: 5, jul: 6, ago: 7, sept: 8, sep: 8, oct: 9, nov: 10, dic: 11 };
  var NOMBRES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  function limpiar(t) { return JSON.parse(t.replace(/^\)\]\}',?\n?/, "")); }
  async function serie(term, time) {
    var req = { comparisonItem: [{ keyword: term, geo: "CL", time: time || "today 5-y" }], category: 0, property: "" };
    var ex = limpiar(await (await fetch("/trends/api/explore?hl=es-419&tz=180&req=" + encodeURIComponent(JSON.stringify(req)))).text());
    var w = ex.widgets.filter(function (x) { return x.id === "TIMESERIES"; })[0];
    var md = limpiar(await (await fetch("/trends/api/widgetdata/multiline?hl=es-419&tz=180&req=" + encodeURIComponent(JSON.stringify(w.request)) + "&token=" + w.token)).text());
    return md["default"].timelineData.map(function (p) { return { t: p.formattedAxisTime || p.formattedTime, v: p.value[0] }; });
  }
  function analizar(d) {
    var suma = Array(12).fill(0), n = Array(12).fill(0);
    d.forEach(function (p) { var m = MESES[(p.t.split(" ")[1] || "").replace(".", "")]; if (m != null) { suma[m] += p.v; n[m]++; } });
    var prom = suma.map(function (s, i) { return n[i] ? s / n[i] : 0; });
    var media = prom.reduce(function (a, b) { return a + b; }, 0) / 12 || 1;
    var idx = prom.map(function (a) { return Math.round(a / media * 100); });
    var ult = d.slice(-4).reduce(function (a, p) { return a + p.v; }, 0), antes = d.slice(-56, -52).reduce(function (a, p) { return a + p.v; }, 0);
    return { indice: idx, pico: NOMBRES[idx.indexOf(Math.max.apply(null, idx))], vsAnio: antes ? Math.round(ult / antes * 100) / 100 : null };
  }
  var GT = window.GT = {
    listo: true, resultado: {},
    estacionalidad: function (terminos) {
      GT.listo = false; GT.resultado = {};
      (async function () {
        for (var i = 0; i < terminos.length; i++) {
          try { GT.resultado[terminos[i]] = analizar(await serie(terminos[i])); }
          catch (e) { GT.resultado[terminos[i]] = { error: String(e.message || e) }; }
          await new Promise(function (r) { setTimeout(r, 1500); });
        }
        GT.listo = true;
      })();
      return "Corriendo " + terminos.length + " términos; revisa GT.listo";
    },
    tabla: function () {
      var mes = new Date().getMonth(), sig = (mes + 1) % 12;
      return Object.keys(GT.resultado).map(function (k) {
        var r = GT.resultado[k];
        if (r.error) return k + ": error " + r.error;
        return k + " | pico " + r.pico + " | " + NOMBRES[mes] + " " + r.indice[mes] + " | " + NOMBRES[sig] + " " + r.indice[sig] + " | vs año pasado " + r.vsAnio;
      }).join("\n");
    }
  };
  return "GT listo: GT.estacionalidad([...]), GT.listo, GT.tabla()";
})();
