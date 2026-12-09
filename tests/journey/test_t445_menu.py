"""T-445 (REQ-231): el número de la pestaña en el menú se explica en «Qué falta para dictaminar» y
coincide con la suma de sus partes."""
import re

from tests.journey.test_t442_resumen import caso, evaluacion, portada  # noqa: F401


def _menu(html):
    pestana = html[html.index('data-seccion="evaluacion"'):]
    pestana = pestana[:pestana.index("</a>")]
    return int(re.search(r'<span class="c" aria-hidden="true">(\d+)</span>', pestana).group(1))


def test_req231_el_numero_del_menu_se_explica_y_es_la_suma_de_sus_partes(client, caso):  # noqa: F811
    for html in (evaluacion(client, caso), portada(client, caso)):
        nota = re.search(r'id="rv-menu">([^<]+)<', html).group(1)
        total = int(re.search(r"El número del menú \((\d+)\)", nota).group(1))
        partes = [int(n) for n in re.findall(r"(\d+) (?:punto|informe|observaci)", nota)]
        assert total == sum(partes) == _menu(html)


def test_req227_la_confirmacion_en_conjunto_va_en_su_renglon(client, caso):  # noqa: F811
    html = evaluacion(client, caso)
    if "Confirmar en conjunto" in html:
        assert 'class="rv-conf"' in html
