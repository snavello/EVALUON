"""T-456 (REQ-231): el control de los grupos del Cuadro lee el total que se evalúa en las cuatro formas del rótulo."""
from evaluon.journey import control_cuadro
from evaluon.journey.views.cuadro import cuantos


def _html(*labels):
    return "".join(f'<span class="cu-gl">Grupo · {label}</span>' for label in labels)


def test_grupos_de_lee_las_cuatro_formas_del_rotulo():
    labels = [cuantos(14, 14, 14), cuantos(14, 5, 14), cuantos(14, 14, 15), cuantos(14, 5, 15), cuantos(1, 1, 1)]
    assert control_cuadro.grupos_de(_html(*labels)) == [14, 14, 14, 14, 1]
