"""REQ-192 (T-379): el requisito se muestra con la oración completa del pliego y su número de
punto. Parte 1: la oración sale del punto; parte 2: cada pantalla la dibuja. Material inventado
(P4)."""

import re

import pytest

from evaluon.journey import points


def punto(text, marked, label="7.1.", path=""):
    """Un `Point` inventado con `marked` (lista de fragmentos) marcado dentro de `text`."""
    cuts, cursor = [], 0
    for fragment in marked:
        at = text.index(fragment, cursor)
        cuts += [(text[cursor:at], False), (fragment, True)]
        cursor = at + len(fragment)
    cuts.append((text[cursor:], False))
    parts = tuple((t, m) for t, m in cuts if t)
    return points.Point(label=label, where="Pliego", parts=parts, head=parts, long=False,
                        chars=len(text), segment_id=1, path=path)


def vista(sentence):
    """La oración con el fragmento entre corchetes."""
    return "".join(f"[{t}]" if m else t for t, m in sentence.parts)


def test_el_fragmento_al_comienzo_del_punto_da_la_primera_oracion():
    """REQ-192: el fragmento está en la primera oración: se muestra esa y no las otras."""
    found = points.sentences_of_point(punto(
        "7.1. Se presentará la garantía en el plazo fijado. Luego se verá. Fin del texto.",
        ["Se presentará la garantía"]))
    assert [(s.label, vista(s)) for s in found] == [
        ("7.1", "[Se presentará la garantía] en el plazo fijado.")]


def test_el_fragmento_en_el_medio_da_su_oracion():
    """REQ-192: el fragmento está en la del medio."""
    found = points.sentences_of_point(punto(
        "7.1. Primera cosa aquí. La nota se deberá adjuntar al sistema, si procede. Última.",
        ["se deberá adjuntar al sistema"]))
    assert [vista(s) for s in found] == ["La nota [se deberá adjuntar al sistema], si procede."]


def test_el_fragmento_al_final_da_la_ultima_oracion():
    """REQ-192: el fragmento está en la última."""
    found = points.sentences_of_point(punto(
        "7.1. Una. Dos cosas más. Y toda la nota debe firmarse en original.",
        ["debe firmarse en original"]))
    assert [vista(s) for s in found] == ["Y toda la nota [debe firmarse en original]."]


def test_un_punto_de_una_sola_oracion_es_el_punto_entero_sin_su_encabezado():
    """REQ-192: una sola oración: el punto entero; el «7.1.» va en la pastilla, no se repite."""
    found = points.sentences_of_point(punto(
        "7.1. La documentación se adjuntará electrónicamente en el sistema.",
        ["se adjuntará electrónicamente"]))
    assert [(s.label, vista(s), s.trimmed) for s in found] == [
        ("7.1", "La documentación [se adjuntará electrónicamente] en el sistema.", False)]


def test_el_encabezado_sin_punto_final_o_en_otra_linea_tampoco_se_repite():
    """REQ-192: el encabezado no se repite aunque venga solo en su línea."""
    found = points.sentences_of_point(punto(
        "7.1.\nLa nota se firmará en original.", ["se firmará"]))
    assert [vista(s) for s in found] == ["La nota [se firmará] en original."]
    sin_punto = points.sentences_of_point(punto(
        "La nota se firmará en original.", ["se firmará"], label=""))
    assert [(s.label, vista(s)) for s in sin_punto] == [("", "La nota [se firmará] en original.")]


def test_el_encabezado_marcado_dentro_del_fragmento_tambien_va_solo_en_la_pastilla():
    """REQ-192: si la cita incluye el «1.1.» del comienzo, el texto no lo repite."""
    found = points.sentences_of_point(punto("1.1. Resma de quinientas hojas.",
                                            ["1.1. Resma de quinientas hojas."], label="1.1."))
    assert [(s.label, vista(s)) for s in found] == [("1.1", "[Resma de quinientas hojas.]")]


def test_un_titulo_no_es_un_numero_de_punto_ni_se_quita_del_texto():
    """REQ-192: el encabezado «OBJETO» no va a la pastilla y su texto queda."""
    found = points.sentences_of_point(punto("OBJETO se firmará hoy.", ["se firmará"],
                                            label="OBJETO"))
    assert [(s.label, vista(s)) for s in found] == [("", "OBJETO [se firmará] hoy.")]


@pytest.mark.parametrize("texto", [
    "Según el Art. 5 de la norma la nota se firmará en original.",
    "Conforme N° 3 y el inc. b) la nota se firmará en original.",
    "Se aplica la Disp. 247/2022 y la nota se firmará en original.",
    "Un precio de $ 1.000 y la nota se firmará en original.",
    "Ver el punto 7.1. La nota se firmará en original.".replace("7.1. La", "7.1 la"),
])
def test_las_abreviaturas_y_los_numeros_no_cortan_la_oracion(texto):
    """REQ-192: «Art. 5», «N° 3», «inc. b)», «Disp. 247/2022», «$ 1.000» no son fin de oración."""
    found = points.sentences_of_point(punto("7.1. " + texto, ["se firmará"]))
    assert len(found) == 1
    assert vista(found[0]) == texto.replace("se firmará", "[se firmará]")


def test_una_abreviatura_seguida_de_mayuscula_no_corta():
    """REQ-192: «Art. Siguiente» y «S.A. Presentará» siguen en la misma oración."""
    texto = "El Art. Siguiente y la firma S.A. Presentará la nota se firmará en original."
    found = points.sentences_of_point(punto("7.1. " + texto, ["se firmará"]))
    assert [vista(s) for s in found] == [texto.replace("se firmará", "[se firmará]")]


def test_el_punto_y_coma_y_el_salto_de_linea_cortan():
    """REQ-192: el punto y coma seguido de mayúscula y el salto de línea terminan la oración."""
    found = points.sentences_of_point(punto(
        "7.1. Primera parte; La segunda se firmará hoy\nTercera línea.", ["se firmará"]))
    assert [vista(s) for s in found] == ["La segunda [se firmará] hoy"]


def test_una_oracion_larga_se_recorta_por_palabras_sin_cortar_el_fragmento():
    """REQ-192: pasados 320 caracteres, una ventana alrededor del fragmento con «…» del lado
    cortado; el fragmento va entero."""
    antes = " ".join(f"antes{n}" for n in range(60))
    despues = " ".join(f"despues{n}" for n in range(60))
    fragmento = "debe adjuntarse al sistema"
    found = points.sentences_of_point(punto(f"7.1. {antes} {fragmento} {despues}.", [fragmento]))
    assert len(found) == 1 and found[0].trimmed
    texto = found[0].text
    assert texto.startswith("… ") and texto.endswith(" …")
    assert ("debe adjuntarse al sistema", True) in found[0].parts
    assert len(texto) <= points.SENTENCE_CHARS + 6
    cuerpo = texto[2:-2]
    assert all(re.fullmatch(r"(antes|despues)\d+|debe|adjuntarse|al|sistema", w)
               for w in cuerpo.split())  # ninguna palabra cortada


def test_la_oracion_larga_recortada_solo_por_un_lado_pone_los_puntos_suspensivos_de_ese_lado():
    """REQ-192: el «…» va solo del lado que se cortó."""
    despues = " ".join(f"despues{n}" for n in range(80))
    found = points.sentences_of_point(punto(f"7.1. Se debe firmar {despues}.", ["Se debe firmar"]))
    assert not found[0].text.startswith("…") and found[0].text.endswith(" …")


def test_un_fragmento_mas_largo_que_el_limite_va_entero():
    """REQ-192: el fragmento nunca se corta aunque solo supere el largo."""
    fragmento = " ".join(f"palabra{n}" for n in range(80))
    found = points.sentences_of_point(punto(f"7.1. Antes de todo {fragmento} y nada más.",
                                            [fragmento]))
    assert (fragmento, True) in found[0].parts


def test_dos_citas_en_la_misma_oracion_son_una_sola_oracion():
    """REQ-192: dos citas que caen en la misma oración dan una."""
    found = points.sentences_of_point(punto(
        "7.1. La nota se firmará y se sellará en original.", ["se firmará", "se sellará"]))
    assert [vista(s) for s in found] == ["La nota [se firmará] y [se sellará] en original."]


def test_dos_citas_en_oraciones_contiguas_van_juntas_y_lejanas_van_separadas():
    """REQ-192: contiguas, una sola; lejos una de otra, una oración por cada una."""
    texto = "7.1. Uno se firmará. Dos se sellará. Tres sin nada. Cuatro sin nada. Cinco se archivará."
    juntas = points.sentences_of_point(punto(texto, ["se firmará", "se sellará"]))
    assert [vista(s) for s in juntas] == ["Uno [se firmará]. Dos [se sellará]."]
    lejos = points.sentences_of_point(punto(texto, ["se firmará", "se archivará"]))
    assert [vista(s) for s in lejos] == ["Uno [se firmará].", "Cinco [se archivará]."]


def test_un_punto_sin_marca_no_da_oraciones():
    """REQ-192: sin fragmento ubicado no se inventa una oración (quien dibuja muestra la cita)."""
    assert points.sentences_of_point(punto("7.1. Un texto cualquiera.", [])) == []


@pytest.mark.parametrize("comienzo", [
    "Deberá elegir la que le corresponda", "Los mismos deberán ser cargados", "En tal caso, deberá consignar",
    "La misma deberá ser efectuada", "Las mismas se deberán cargar", "Dicho plazo se contará",
    "A tal efecto se presentará", "Se deberán cargar", "Será evaluado", "Debiendo constar"])
def test_una_oracion_sin_sujeto_lleva_antepuesta_la_oracion_anterior(comienzo):
    """REQ-192: «Los mismos…», «Deberá…», «En tal caso…» no dicen de qué hablan: va antes la
    oración anterior del punto, sin marcar."""
    texto = f"7.5. Se presentarán los anexos técnicos. {comienzo} hoy mismo."
    found = points.sentences_of_point(punto(texto, [comienzo], label="7.5."))
    assert [(s.label, vista(s)) for s in found] == [
        ("7.5", f"Se presentarán los anexos técnicos. [{comienzo}] hoy mismo.")]


def test_una_oracion_con_sujeto_no_lleva_la_anterior():
    """REQ-192: «Adicionalmente, el oferente deberá…» tiene sujeto: sola alcanza."""
    found = points.sentences_of_point(punto(
        "7.1. Se presentarán anexos. Adicionalmente, el oferente deberá firmar.",
        ["deberá firmar"]))
    assert [vista(s) for s in found] == ["Adicionalmente, el oferente [deberá firmar]."]


def test_la_oracion_anterior_larga_se_muestra_por_su_final_y_sin_anterior_queda_como_esta():
    """REQ-192: pasados 180 caracteres se muestra el final de la anterior con «…» adelante; si no
    hay anterior en el punto, la oración queda sola."""
    largo = " ".join(f"palabra{n}" for n in range(60))
    found = points.sentences_of_point(punto(f"7.5. {largo}. Los mismos se firmarán.",
                                            ["se firmarán"], label="7.5."))
    texto = found[0].text
    assert texto.startswith("… palabra") and texto.endswith("Los mismos se firmarán.")
    assert len(texto.split(". Los mismos")[0]) <= points.LEAD_MAX + 3
    solo = points.sentences_of_point(punto("7.5. Los mismos se firmarán.", ["se firmarán"],
                                           label="7.5."))
    assert [vista(s) for s in solo] == ["Los mismos [se firmarán]."]


def test_lo_marcado_que_es_toda_la_oracion_no_se_marca():
    """REQ-192: el resaltado distingue una parte; si el fragmento es toda la oración, sin marca."""
    todo = points.sentences_of_points([punto("7.1. Resma de papel A4.", ["Resma de papel A4."])])
    assert [(s.label, vista(s)) for s in todo] == [("7.1", "Resma de papel A4.")]
    parte = points.sentences_of_points([punto("7.1. Resma de papel A4.", ["papel"])])
    assert [vista(s) for s in parte] == ["Resma de [papel] A4."]
    guardada = points.sentences_of_points([punto("7.1. Resma de papel A4.", ["Resma de papel A4."])],
                                          keep_marks=True)
    assert [vista(s) for s in guardada] == ["[Resma de papel A4.]"]


RUTA = ("Pliego de Bases y Condiciones Particulares › Sección I › 17. Criterios de adjudicación "
        "› 17.1 › tabla 1")


def test_un_requisito_de_una_tabla_usa_el_punto_de_la_ruta_y_el_titulo_del_antecesor():
    """REQ-192: label «tabla 1»: pastilla «punto 17.1» y el título «Criterios de adjudicación:»
    (sin su número) delante del texto."""
    found = points.sentences_of_point(punto(
        "Total Por Renglón X Por grupo de Renglones", ["Por Renglón X"], label="tabla 1",
        path=RUTA))
    assert [(s.label, vista(s)) for s in found] == [
        ("17.1", "Criterios de adjudicación: Total [Por Renglón X] Por grupo de Renglones")]


def test_un_tramo_con_titulo_toma_el_punto_de_la_ruta_sin_anteponer_titulo():
    """REQ-192: label que no es número ni tabla: la pastilla sale de la ruta; el texto queda."""
    found = points.sentences_of_point(punto(
        "OBJETO se firmará hoy.", ["se firmará"], label="OBJETO",
        path="Pliego › 3. Objeto › 3.2 › OBJETO"))
    assert [(s.label, vista(s)) for s in found] == [("3.2", "OBJETO [se firmará] hoy.")]


def test_el_tope_de_una_fila_corta_por_palabras_con_puntos_suspensivos():
    """REQ-192: el texto total de una fila no pasa de ~340 caracteres; lo demás se corta por
    palabras con «…»."""
    largo = " ".join(f"palabra{n}" for n in range(200))
    uno = points.sentences_of_points([punto(f"7.1. Previa corta. {largo}.", [largo])])
    dos = points.limit(points.sentences_of_points([punto(
        f"7.1. Se firma. {largo}. Otra cosa que se sella hoy.", ["Se firma", "Otra cosa"])]))
    cortado = points.limit(uno)
    assert len(cortado[0].text) <= points.ROW_CHARS + 2 and cortado[0].text.endswith(" …")
    cuerpo = cortado[0].text.removeprefix("… ")[:-2]
    assert all(re.fullmatch(r"palabra\d+", w) for w in cuerpo.split())
    assert sum(len(s.text) for s in dos) <= points.ROW_CHARS + 4
    corta = points.sentences_of_points([punto("7.1. Una cosa breve.", ["breve"])])
    assert points.limit(corta) == corta


def test_una_fila_tecnica_empieza_por_su_renglon_sin_repetirlo():
    """REQ-192: «1. RENGLÓN N° 1 - ALIMENTO…» pasa a «Renglón 1 · ALIMENTO…»."""
    linea = "1. RENGLÓN N° 1 - ALIMENTO BALANCEADO PARA CANES - MARCA X - MAXI ADULT."
    found = points.sentences_of_points([punto(linea, [linea], label="")])
    lead = points.technical_lead(found, [1])
    assert lead[0].text == "Renglón 1 · ALIMENTO BALANCEADO PARA CANES - MARCA X - MAXI ADULT."
    otro = points.sentences_of_points([punto("Entrega en depósito central.", ["Entrega"], label="")])
    assert points.technical_lead(otro, [2])[0].text.startswith("Renglón 2 · Entrega")


# --- Las pantallas ---------------------------------------------------------------------------------

PUNTO = ('7.1. Los plazos corren en días hábiles. La documentación que se solicite en el presente '
         'punto se deberá adjuntar electrónicamente en el sistema "Portal de Compras", en caso que '
         'se indique, deberá también presentarse físicamente. Fin del punto.')
FRAGMENTO = "se deberá adjuntar electrónicamente en el sistema"
ORACION_ENTERA = ('La documentación que se solicite en el presente punto')


def fragmentar(requisito, texto=PUNTO, fragmento=FRAGMENTO, label="7.1.", path=None):
    """Deja la única cita de `requisito` como un fragmento sin sujeto de un punto inventado del
    pliego (un tramo nuevo, copia del de la cita: los tramos no se modifican)."""
    from django.db import connection

    from evaluon.tenders import models as m

    with connection.cursor() as cursor:  # las filas de una matriz validada no se cambian: solo en la prueba
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("ALTER TABLE tenders_requirement_quote DISABLE TRIGGER USER")
    cita = requisito.quotes.order_by("order").first()
    tramo = cita.segment
    ultimo = m.Segment.objects.filter(reading=tramo.reading).order_by("-order").first().order
    tramo.pk = None
    tramo.order, tramo.key, tramo.label, tramo.text = ultimo + 1, f"t379-{ultimo + 1}", label, texto
    if path is not None:
        tramo.path = path
    tramo.char_end = tramo.char_start + len(texto)
    tramo.save()
    desde = tramo.char_start + texto.index(fragmento)
    requisito.quotes.exclude(pk=cita.pk).delete()
    cita.segment, cita.char_start, cita.char_end, cita.text = (
        tramo, desde, desde + len(fragmento), fragmento)
    cita.save()
    return requisito


def esperado(html_texto):
    """Lo que debe leerse en pantalla de la oración del requisito, sin etiquetas."""
    return " ".join(re.sub(r"<[^>]+>", "", html_texto).split())


def oracion_en(html, numero_punto="7.1"):
    """Comprueba que `html` trae la oración completa con su pastilla y el fragmento resaltado."""
    assert f'<span class="rq-punto">punto {numero_punto}</span>' in html
    assert f"<mark>{FRAGMENTO}</mark>" in html
    assert "La documentación que se solicite en el presente punto <mark>" in html
    assert 'en el sistema</mark> "Portal de Compras", en caso que se indique, deberá también' in \
        html.replace("&quot;", '"')
    assert "Los plazos corren" not in html.split(f"<mark>{FRAGMENTO}</mark>")[0][-400:]


def _crudo(parts, label="tabla 1"):
    """Un `Point` inventado armado con sus partes tal cual (sin buscar los fragmentos)."""
    return points.Point(label=label, where="Pliego", parts=parts, head=parts, long=False,
                        chars=sum(len(t) for t, _ in parts), segment_id=1)


@pytest.mark.parametrize("parts", [
    (("\n", False), (" ", True), ("el", False)),
    (("Los oferentes presentarán la póliza.", False), ("\n", True),
     ("Se verificará en el acto.", False)),
])
def test_un_resaltado_en_blanco_no_tira_la_pantalla(parts):
    """REQ-192 (auditoría de la 026): si lo marcado de un punto es solo espacio o un salto de línea,
    las oraciones salen igual (sin resaltar), sin `IndexError`, y `limit` y `technical_lead` las
    aceptan."""
    found = points.sentences_of_points([_crudo(parts)])
    assert all(not marked for s in found for _, marked in s.parts)
    assert found, "la oración sale, sin resaltar"
    assert all(not marked for s in points.technical_lead(points.limit(found), [1])
               for _, marked in s.parts)


def test_un_resaltado_en_blanco_junto_a_uno_real_no_suma_oraciones():
    """REQ-192: el resaltado en blanco se descarta; queda la oración del resaltado real."""
    parts = (("Uno se firmará.", False), (" ", True), ("Dos ", False), ("se archivará", True),
             (".", False))
    assert [vista(s) for s in points.sentences_of_points([_crudo(parts, "7.1.")])] == \
        ["Dos [se archivará]."]
