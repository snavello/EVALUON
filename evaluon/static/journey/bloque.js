/* Confirmar en bloque (027, T-383, REQ-204): solo mejora la lista. Sin este archivo la lista funciona
   igual: el número de «Se aplica a N puntos» es el de la lista completa y el servidor confirma
   únicamente lo que quedó tildado (y vuelve a comprobar cada punto). */
(function () {
  var form = document.getElementById('bl-form');
  if (!form) return;
  var aplica = document.querySelector('#bl-aplica b');
  var boton = document.getElementById('bl-confirmar');
  var cajas = form.querySelectorAll('input[name="resultado"]');
  function contar() {
    var n = form.querySelectorAll('input[name="resultado"]:checked').length;
    var punto = n === 1 ? '1 punto' : n + ' puntos';
    if (aplica) aplica.textContent = punto;
    if (boton) {
      boton.textContent = n === 1 ? 'Confirmar el punto' : 'Confirmar los ' + n + ' puntos';
      boton.disabled = n === 0;
    }
    for (var i = 0; i < cajas.length; i++) {
      cajas[i].closest('li').classList.toggle('no', !cajas[i].checked);
    }
  }
  form.addEventListener('change', contar);
  contar();
})();
