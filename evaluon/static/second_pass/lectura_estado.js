/* Mantiene al día el estado del envío (o de la revisión de archivos) de las pantallas «Segunda lectura de los
   «Cumple»» (T-503, REQ-242) y «Segunda lectura» (T-504, REQ-216). Recorre todas las cajas en curso de la página
   (`.slc-estado[data-slc-url]`), cada una con su ruta de solo lectura y su ancla, y las consulta cada 2 segundos;
   al terminar o fallar recarga la pantalla una vez en el ancla de la caja. Si la consulta falla, sigue
   intentando. Cargarlo dos veces no duplica consultas. Sin este script la pantalla se lee igual y el enlace
   «Actualizar» la recarga. */
(function () {
  "use strict";
  if (window.__slcEstadoActivo) { return; }
  window.__slcEstadoActivo = true;
  if (!window.fetch) { return; }
  var EN_CURSO = { en_espera: true, leyendo: true };
  var recargando = false;

  function recargar(ancla) {
    if (recargando) { return; }
    recargando = true;
    try { history.replaceState(null, "", location.pathname + location.search + "#" + ancla); } catch (e) { /* nada */ }
    location.reload();
  }

  function vigilar(caja) {
    var url = caja.getAttribute("data-slc-url");
    var modo = caja.getAttribute("data-slc-modo");
    var ancla = caja.getAttribute("data-slc-ancla");

    function parte(nombre) { return caja.querySelector('[data-slc="' + nombre + '"]'); }

    function barra(porcentaje, rotulo) {
      var pista = parte("pista"), v = parte("barra"), t = parte("avance-t");
      if (pista) { pista.setAttribute("aria-valuenow", String(porcentaje)); pista.setAttribute("aria-label", rotulo); }
      if (v) { v.className = "sl-pista-v p" + porcentaje; }
      if (t) { t.textContent = rotulo; }
    }

    function pintar(d) {
      if (modo === "clasif") {
        if (!d.clasificando) { recargar(ancla); return false; }
        barra(d.clasificando.percent, d.clasificando.progress_label);
        return true;
      }
      if (!d.kind || !EN_CURSO[d.kind]) { recargar(ancla); return false; }
      var frase = parte("frase"), tiempo = parte("tiempo"), avance = parte("avance");
      if (frase) { frase.textContent = d.headline; }
      if (tiempo) { tiempo.textContent = d.elapsed; }
      (d.steps || []).forEach(function (p) {
        var li = caja.querySelector('[data-slc-paso="' + p.key + '"]');
        if (!li) { return; }
        li.textContent = p.label;
        li.className = "slc-paso slc-paso-" + p.state;
        if (p.state === "actual") { li.setAttribute("aria-current", "step"); } else { li.removeAttribute("aria-current"); }
      });
      if (avance) { avance.hidden = d.kind !== "leyendo"; }
      barra(d.percent, d.progress_label);
      return true;
    }

    function consultar() {
      if (recargando) { return; }
      fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" }, cache: "no-store" })
        .then(function (r) { if (!r.ok) { throw new Error("estado"); } return r.json(); })
        .then(function (d) { if (pintar(d)) { setTimeout(consultar, 2000); } })
        .catch(function () { setTimeout(consultar, 2000); });
    }

    setTimeout(consultar, 2000);
  }

  var cajas = document.querySelectorAll(".slc-estado[data-slc-url]");
  for (var i = 0; i < cajas.length; i++) { vigilar(cajas[i]); }
})();
