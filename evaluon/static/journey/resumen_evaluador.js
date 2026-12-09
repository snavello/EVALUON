/* La lista de puntos de «Evaluación y dictamen» (feature 031, T-442; REQ-228). Sin este script la lista
   se lee y se filtra igual (la dirección lleva el filtro). Con él, resalta (borde y sombra) la tarjeta que
   está en el centro de la pantalla, además de la que tiene el foco o el mouse encima (eso lo hace el CSS).
   También abre el `<details>` que contiene la dirección (`#d-…`) si el navegador no lo hizo. */
(function () {
  "use strict";
  var cards = [].slice.call(document.querySelectorAll(".rv-puntos > .dec"));
  function open(id) {
    var el = id && document.getElementById(decodeURIComponent(id));
    for (var d = el && el.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) {
      d.open = true;
    }
    if (el) { el.scrollIntoView(); }
  }
  if (location.hash.length > 1) { open(location.hash.slice(1)); }
  window.addEventListener("hashchange", function () { open(location.hash.slice(1)); });
  if (!cards.length || !("IntersectionObserver" in window)) { return; }
  function mark(card) {
    cards.forEach(function (c) { c.classList.toggle("rv-actual", c === card); });
  }
  var io = new IntersectionObserver(function (entries) {
    var seen = entries.filter(function (e) { return e.isIntersecting; })
      .sort(function (a, b) { return b.intersectionRatio - a.intersectionRatio; })[0];
    if (seen) { mark(seen.target); }
  }, { rootMargin: "-35% 0px -45% 0px", threshold: [0, 0.5, 1] });
  cards.forEach(function (c) {
    io.observe(c);
    c.addEventListener("focusin", function () { mark(c); });
    c.addEventListener("click", function () { mark(c); });
  });
})();
