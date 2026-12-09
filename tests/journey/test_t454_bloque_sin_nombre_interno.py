"""T-454 (REQ-232): «Confirmar en bloque» no muestra el nombre interno de una regla."""
from types import SimpleNamespace

from evaluon.journey import bloque


def _item(regla):
    result = SimpleNamespace(pk=1, facts={"regla": regla}, outcome="cumple", applies=True)
    return SimpleNamespace(result=result, ground="regla")


def _fundamento(regla, monkeypatch):
    monkeypatch.setattr(bloque.not_applicable, "is_not_applicable", lambda result: False)
    grounds = SimpleNamespace(offer={}, portal={})
    return bloque._fundamento(_item(regla), grounds)


def test_req232_la_regla_de_partes_impuestas_se_dice_en_llano(monkeypatch):
    texto = _fundamento("cumple_con_partes_impuestas", monkeypatch)
    assert "cumple_con_partes_impuestas" not in texto
    assert "el pliego lo impone" in texto


def test_req232_una_regla_sin_frase_no_muestra_su_nombre(monkeypatch):
    texto = _fundamento("regla_nueva_sin_frase", monkeypatch)
    assert "regla_nueva_sin_frase" not in texto and "_" not in texto
