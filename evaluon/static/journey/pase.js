/* Pase de hoja solo al entrar (REQ-139; ADR-0075; T-510). La hoja gira una vez, al pasar de la
   pantalla de ingreso a la primera pantalla; entre las demás pantallas el cambio es directo: la
   transición se saltea en la página que se va (`pageswap`) y en la que llega (`pagereveal`). La
   dirección de la pantalla de ingreso viene en `data-ingreso` de la etiqueta de este script. Sin
   este archivo, o en un navegador sin transiciones entre documentos, no hay animación. */
(function () {
  "use strict";
  var login = document.currentScript && document.currentScript.dataset.ingreso;
  function isLogin(url) { return !!login && new URL(url, location.href).pathname === login; }
  window.addEventListener("pageswap", function (event) {
    if (event.viewTransition && !isLogin(location.href)) { event.viewTransition.skipTransition(); }
  });
  window.addEventListener("pagereveal", function (event) {
    if (!event.viewTransition) { return; }
    var from = window.navigation && navigation.activation && navigation.activation.from;
    if (!from || !isLogin(from.url) || isLogin(location.href)) { event.viewTransition.skipTransition(); }
  });
})();
