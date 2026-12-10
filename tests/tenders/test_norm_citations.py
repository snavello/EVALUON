"""T-467 (spec 032, REQ-238): reconocer en el texto de un requisito el artículo de una norma que
cita, resolverlo contra la base de normativa y guardarlo en `Requirement.norm_citations`. Normas y
pliegos inventados (P4); una norma de dos documentos, cuerpo y anexo."""

from datetime import date

import pytest
from django.utils import timezone

from evaluon.tenders.models import Requirement
from evaluon.tenders.proposal import norm_citations as nc
from tests.tenders.scripted import script  # noqa: F401
from tests.tenders.test_validation import case  # noqa: F401

pytestmark = pytest.mark.django_db

ON = date(2021, 3, 1)


def keys(text):
    return [(c.norma, c.article, c.inciso) for c in nc.parse(text)]


# --- El analizador (sin base) -------------------------------------------------------------------


def test_recognizes_article_inciso_and_norm_with_number_and_year():
    """REQ-238: «artículo 7, inciso m» de una norma con número y año."""
    [cite] = nc.parse("Cumplir con el artículo 7, inciso m) del Decreto N.º 1100/2000 vigente.")
    assert (cite.norma, cite.article, cite.inciso) == ("Decreto 1100/2000", "7", "m")
    assert cite.text.startswith("artículo 7, inciso m)") and cite.text.endswith("1100/2000")


def test_forms_art_abbreviation_ordinal_and_inc_dot():
    """REQ-238: `art.`, `Art. 7º` e `inc.` valen igual; sin inciso, el inciso queda vacío."""
    assert keys("Según art. 7º inc. d) de la Ley 5000/2010.") == [("Ley 5000/2010", "7", "d")]
    assert keys("Según Art. 12 de la Ley Nº 5000/2010.") == [("Ley 5000/2010", "12", "")]


def test_two_digit_year_50_or_more_is_19xx_and_less_is_20xx():
    """REQ-238: `297/03` es 2003; `1023/01` es 2001; `70/95` es 1995; `100/50` es 1950."""
    assert keys("art. 3 de la Disposición 297/03") == [("Disposición 297/2003", "3", "")]
    assert keys("art. 3 del Decreto 1023/01") == [("Decreto 1023/2001", "3", "")]
    assert keys("art. 3 del Decreto 70/95") == [("Decreto 70/1995", "3", "")]
    assert keys("art. 3 del Decreto 100/50") == [("Decreto 100/1950", "3", "")]


def test_several_articles_of_the_same_norm():
    """REQ-238: «artículos 16, 17 y 18 de…», «artículos 5 y 6» y «16 a 18»; todos salen."""
    assert [k[1] for k in keys("los artículos 16, 17 y 18 de la Ley 5000/2010")] == [
        "16", "17", "18"]
    assert [k[1] for k in keys("los arts. 5 y 6 de la Ley 5000/2010")] == ["5", "6"]
    assert [k[1] for k in keys("los artículos 16 a 18 de la Ley 5000/2010")] == [
        "16", "17", "18"]


def test_several_citations_in_a_requirement():
    """REQ-238: «art. 38 … y art. 7 inc. d) …» y dos normas distintas en la misma oración."""
    assert keys("Según art. 38 y art. 7 inc. d) del Decreto 1100/2000.") == [
        ("Decreto 1100/2000", "38", ""), ("Decreto 1100/2000", "7", "d")]
    assert keys("art. 38 de la Ley 1000/2010 y art. 7 del Decreto 2000/2011") == [
        ("Ley 1000/2010", "38", ""), ("Decreto 2000/2011", "7", "")]
    assert keys("Ver artículo 4 de la Ley 1000/2010. Además artículo 9 del Decreto 20/99.") == [
        ("Ley 1000/2010", "4", ""), ("Decreto 20/1999", "9", "")]


def test_inciso_first_and_several_incisos():
    """REQ-238: «el inciso d) del artículo 7 del…» y «incisos a) y e)» dan una cita por inciso."""
    assert keys("el inciso d) del artículo 7 del Decreto 1100/2000") == [
        ("Decreto 1100/2000", "7", "d")]
    assert keys("artículo 7, incisos a) y e) del Decreto 1100/2000") == [
        ("Decreto 1100/2000", "7", "a"), ("Decreto 1100/2000", "7", "e")]


def test_resolucion_general_and_decision_administrativa_types():
    """REQ-238: el tipo con dos palabras se reconoce entero."""
    assert keys("art. 2 de la Resolución General 4052/17") == [
        ("Resolución General 4052/2017", "2", "")]
    assert keys("art. 2 de la Decisión Administrativa 5/2020") == [
        ("Decisión Administrativa 5/2020", "2", "")]


def test_article_without_norm_number_and_year_is_not_associated():
    """REQ-238: «artículo 12 del presente pliego», un nombre de norma sin número, una fecha y
    una norma sin año no se asocian."""
    assert keys("Conforme el artículo 12 del presente pliego.") == []
    assert keys("Según el artículo 12 del Reglamento del Régimen de Contrataciones.") == []
    assert keys("artículo 12 de la Ley vigente al 15/03/2020") == []
    assert keys("artículo 12 de la Ley 5000") == []
    assert keys("artículo 12 del presente pliego y lo dispuesto por el Decreto 1100/2000") == []


def test_article_followed_by_days_or_bis_is_not_taken_as_an_article():
    """REQ-238: «artículo 5 y 10 días» no suma el 10 (y, con «10 días» en el medio, tampoco se asocia
    el 5: no es un puente); «artículo 7 bis» no se confunde con el 7."""
    assert keys("art. 5 y 10 días de la Ley 1000/2010") == []
    assert keys("art. 7 bis de la Ley 1000/2010") == []


# --- La resolución contra la base ---------------------------------------------------------------


@pytest.fixture
def base(make_norm, make_document, make_reading):
    """El Decreto 1100/2000, con cuerpo y anexo; la Ley 5000/2010, con el artículo 5 en el cuerpo
    y en el anexo (ambigua); una norma que modifica el artículo 9 desde 2020."""
    decree = make_norm(norm_type="decreto", number="1100", year=2000)
    body = make_reading(make_document(decree), [
        ("art-1", "ARTICULO 1.- Objeto."),
        ("art-9", "ARTICULO 9.- Texto original del nueve."),
    ])
    annex = make_reading(make_document(decree, part="anexo"), [
        ("art-7", "ARTICULO 7.- Los oferentes deberán:"),
        ("art-7/inc-m", "m) acreditar la inscripción."),
        ("art-7/inc-d", "d) declarar domicilio."),
        ("art-16", "ARTICULO 16.- Dieciseis."),
        ("art-17", "ARTICULO 17.- Diecisiete."),
        ("art-18", "ARTICULO 18.- Dieciocho."),
        ("art-38", "ARTICULO 38.- Treinta y ocho."),
    ])
    law = make_norm(norm_type="ley", number="5000", year=2010)
    make_reading(make_document(law), [("art-5", "ARTICULO 5.- En el cuerpo.")])
    make_reading(make_document(law, part="anexo"), [("art-5", "ARTICULO 5.- En el anexo.")])
    other = make_norm(norm_type="decreto", number="3000", year=2015)
    make_reading(make_document(other), [
        ("art-3", "ARTICULO 3.- Sustitúyese el artículo 9 del Decreto 1100/2000.")])
    return {"decree": decree, "body": body, "annex": annex, "law": law, "other": other}


def resolve(text, on=ON):
    entries = nc.entries_for([text], nc.Resolver(on, 7))
    return entries


def test_resuelta_in_the_annex_with_inciso(base):
    """REQ-238: el artículo 7 inciso m está en el anexo (no en el cuerpo); queda `resuelta` con
    la unidad del inciso, la norma y la versión de la normativa."""
    [entry] = resolve("art. 7, inciso m) del Decreto 1100/2000")
    assert entry["estado"] == nc.RESUELTA
    assert entry["unit_id"] == base["annex"].units_by_key["art-7/inc-m"].pk
    assert entry["norma"] == "Decreto 1100/2000" and entry["articulo"] == "7"
    assert entry["inciso"] == "m" and entry["corpus_version"] == 7 and entry["quitada"] is False
    assert set(entry) == {"texto_citado", "norma", "articulo", "inciso", "estado", "unit_id",
                          "corpus_version", "quitada"}


def test_inciso_is_compared_ignoring_case(base):
    """REQ-238: «inciso M» halla el inciso `m`."""
    [entry] = resolve("art. 7, inc. M) del Decreto 1100/2000")
    assert entry["estado"] == nc.RESUELTA


def test_inciso_no_hallado_keeps_the_article(base):
    """REQ-238: el artículo está y el inciso no: se asocia el artículo y el estado avisa."""
    [entry] = resolve("art. 7, inciso z) del Decreto 1100/2000")
    assert entry["estado"] == nc.INCISO_NO_HALLADO
    assert entry["unit_id"] == base["annex"].units_by_key["art-7"].pk


def test_two_digit_year_resolves_against_the_four_digit_norm(make_norm, make_document,
                                                             make_reading):
    """REQ-238: `297/03` resuelve contra la disposición de 2003."""
    norm = make_norm(norm_type="disposicion", number="297", year=2003)
    reading = make_reading(make_document(norm), [("art-2", "ARTICULO 2.- Dos.")])
    [entry] = resolve("art. 2 de la Disposición N° 297/03")
    assert entry["estado"] == nc.RESUELTA
    assert entry["unit_id"] == reading.units_by_key["art-2"].pk


def test_norma_no_cargada_associates_nothing(base):
    """REQ-238: una norma que no está en la base: `norma_no_cargada`, sin unidad."""
    [entry] = resolve("art. 7 del Decreto 77/1999")
    assert (entry["estado"], entry["unit_id"]) == (nc.NORMA_NO_CARGADA, None)
    assert entry["norma"] == "Decreto 77/1999"


def test_a_norm_not_in_force_on_the_date_is_not_loaded(make_norm, make_document, make_reading):
    """REQ-238: un documento fuera de uso o ya no vigente a la fecha no cuenta."""
    norm = make_norm(norm_type="decreto", number="4000", year=2005)
    make_reading(make_document(norm, effective_to=date(2020, 1, 1)), [("art-2", "ARTICULO 2.- Dos.")])
    assert resolve("art. 2 del Decreto 4000/2005")[0]["estado"] == nc.NORMA_NO_CARGADA
    assert resolve("art. 2 del Decreto 4000/2005", on=date(2019, 1, 1))[0]["estado"] == nc.RESUELTA
    unused = make_norm(norm_type="decreto", number="4001", year=2005)
    make_reading(make_document(unused, in_use=False, version_number=None),
                 [("art-2", "ARTICULO 2.- Dos.")])
    assert resolve("art. 2 del Decreto 4001/2005")[0]["estado"] == nc.NORMA_NO_CARGADA


def test_articulo_no_hallado(base):
    """REQ-238: la norma está y el artículo no."""
    [entry] = resolve("art. 99 del Decreto 1100/2000")
    assert (entry["estado"], entry["unit_id"]) == (nc.ARTICULO_NO_HALLADO, None)


def test_ambigua_when_the_number_is_in_body_and_annex(base):
    """REQ-238: el artículo 5 está en el cuerpo y en el anexo de la Ley 5000/2010: no se elige."""
    [entry] = resolve("art. 5 de la Ley 5000/2010")
    assert (entry["estado"], entry["unit_id"]) == (nc.AMBIGUA, None)


def test_the_current_reading_of_each_document_is_the_one_used(base, make_reading):
    """REQ-238: la lectura reemplazada no cuenta; la vigente del anexo es la de mayor número."""
    document = base["annex"].document
    from evaluon.norms.models import Reading
    Reading.objects.filter(pk=base["annex"].pk).update(superseded_at=timezone.now())
    assert resolve("art. 38 del Decreto 1100/2000")[0]["estado"] == nc.ARTICULO_NO_HALLADO
    new = make_reading(document, [("art-38", "ARTICULO 38.- Nueva lectura.")])
    [entry] = resolve("art. 38 del Decreto 1100/2000")
    assert entry["estado"] == nc.RESUELTA and entry["unit_id"] == new.units_by_key["art-38"].pk


def test_con_cambios_when_the_unit_has_a_modification_in_force(base, make_relation):
    """REQ-238: el artículo 9 lo modifica el Decreto 3000/2015 desde 2020: a 2021 es
    `con_cambios` (con su unidad, para mostrarla); antes de 2020 es `resuelta`."""
    make_relation(base["other"], base["decree"], "modifica", source_unit_key="art-3",
                  target_unit_key="art-9", effective_date=date(2020, 6, 1))
    [entry] = resolve("art. 9 del Decreto 1100/2000")
    assert entry["estado"] == nc.CON_CAMBIOS
    assert entry["unit_id"] == base["body"].units_by_key["art-9"].pk
    assert resolve("art. 9 del Decreto 1100/2000", on=date(2020, 1, 1))[0]["estado"] == nc.RESUELTA


def test_several_citations_all_resolve(base):
    """REQ-238: «artículos 16, 17 y 18 de…» y «art. 38 … y art. 7 inc. d) …» dan todas sus
    entradas, cada una con su estado, sin repetir una cita igual de otro texto."""
    entries = nc.entries_for(
        ["Los artículos 16, 17 y 18 del Decreto 1100/2000.",
         "Art. 38 y art. 7 inc. d) del Decreto 1100/2000. Los artículos 16 del Decreto 1100/2000."],
        nc.Resolver(ON, 7))
    assert [(e["articulo"], e["inciso"], e["estado"]) for e in entries] == [
        ("16", "", "resuelta"), ("17", "", "resuelta"), ("18", "", "resuelta"),
        ("38", "", "resuelta"), ("7", "d", "resuelta")]


def test_the_issuer_only_breaks_a_tie(make_norm, make_document, make_reading):
    """REQ-238: dos normas con el mismo tipo, número y año de organismos distintos: sin el
    organismo en la oración, `ambigua`; con él, la de ese organismo."""
    one = make_norm(norm_type="decreto", number="8000", year=2012, issuer="Ministerio Alfa Beta")
    two = make_norm(norm_type="decreto", number="8000", year=2012, issuer="Ministerio Gamma Delta")
    make_reading(make_document(one), [("art-2", "ARTICULO 2.- Uno.")])
    reading = make_reading(make_document(two), [("art-2", "ARTICULO 2.- Dos.")])
    assert resolve("art. 2 del Decreto 8000/2012")[0]["estado"] == nc.AMBIGUA
    [entry] = resolve("art. 2 del Decreto 8000/2012 del Ministerio Gamma Delta")
    assert entry["unit_id"] == reading.units_by_key["art-2"].pk


# --- Guardar en el requisito --------------------------------------------------------------------


def test_refilling_is_repeatable_and_keeps_removed(base, case):  # noqa: F811
    """REQ-238: llenar dos veces no duplica; una cita marcada `quitada` sigue quitada, aunque
    el texto cambie; el requisito sin citas queda en `[]`."""
    row = Requirement.objects.filter(version=case).order_by("number").first()
    quote = row.quotes.first()
    type(quote).objects.filter(pk=quote.pk).update(
        text="Cumplir el artículo 7, inciso m) del Decreto 1100/2000 y el artículo 99 del "
             "Decreto 77/1999.")
    first = nc.fill_version(case, ON, 7)
    row.refresh_from_db()
    assert [e["estado"] for e in row.norm_citations] == ["resuelta", "norma_no_cargada"]
    assert first["citas"] == 2 and first["cambiados"] == 1 and first["requisitos_con_citas"] == 1
    again = nc.fill_version(case, ON, 7)
    assert again["cambiados"] == 0
    row.refresh_from_db()
    assert len(row.norm_citations) == 2

    marked = [{**row.norm_citations[0], "quitada": True}, row.norm_citations[1]]
    Requirement.objects.filter(pk=row.pk).update(norm_citations=marked)
    type(quote).objects.filter(pk=quote.pk).update(text="Texto sin citas de artículos.")
    nc.fill_version(case, ON, 7)
    row.refresh_from_db()
    assert row.norm_citations == [marked[0]]
    others = Requirement.objects.filter(version=case).exclude(pk=row.pk)
    assert all(r.norm_citations == [] for r in others)


@pytest.fixture
def cites_the_payment(monkeypatch):
    """El pliego del caso no cita artículos: el texto del pago se lee como si citara el artículo 7,
    inciso m del Decreto 1100/2000, sin cambiar nada más del analizador."""
    real = nc.parse

    def parse(text):
        if "pago" in (text or "").lower():
            return real("artículo 7, inciso m) del Decreto 1100/2000")
        return real(text)

    monkeypatch.setattr(nc, "parse", parse)


def test_the_proposal_fills_the_draft_when_it_is_built(cites_the_payment, base, case):  # noqa: F811
    """REQ-238: al armar el borrador de la matriz (`_save`) el requisito que cita el artículo queda
    con su cita resuelta y la versión de la normativa de la propuesta; los demás, con `[]`."""
    rows = {r.pk: r for r in Requirement.objects.filter(version=case)}
    cited = [r for r in rows.values() if r.norm_citations]
    assert len(cited) == 1
    [entry] = cited[0].norm_citations
    assert entry["estado"] == nc.RESUELTA and entry["corpus_version"] == case.run.corpus_version
    assert case.run.counts["norm_citations"]["citas"] == 1


# --- Formas del Pliego Único y del puente (verificación de T-467, H-467-1 a H-467-4) ---------------

UNICO = ("del Pliego Único de Bases y Condiciones Generales aprobado por Disposición N° 70/2023 "
         "(SDG XYZ)")


@pytest.mark.parametrize("name, text, expected", [
    ("A", "El artículo 38, séptimo párrafo, del Anexo de la Disposición N° 900/2021 (ENTE) y del "
          f"artículo 7 inciso d) {UNICO}.",
     [("Disposición 900/2021", "38", ""), ("Disposición 70/2023", "7", "d")]),
    ("B", "El punto g) del artículo 65 del Anexo aprobado por Disposición N° 900/2021 (ENTE).",
     [("Disposición 900/2021", "65", "g")]),
    ("B2", "El artículo 65, punto g) del Anexo aprobado por Disposición N° 900/2021 (ENTE).",
     [("Disposición 900/2021", "65", "g")]),
    ("C", "Los artículos 16, 17 y 18 del Anexo de la Disposición 900/2021.",
     [("Disposición 900/2021", "16", ""), ("Disposición 900/2021", "17", ""),
      ("Disposición 900/2021", "18", "")]),
    ("D", "El inciso e) del artículo 18 del Anexo de la Disposición N° 900/2021.",
     [("Disposición 900/2021", "18", "e")]),
    ("D2", "El inciso e) del artículo 18.", []),
    ("E", "Lo dispuesto en el artículo 2° del Decreto N° 310/2018.",
     [("Decreto 310/2018", "2", "")]),
    ("F", "El art. 43 del Anexo de la Disposición N° 900/2021 (ENTE) y el artículo 11 del Pliego "
          "Único de Bases y Condiciones Generales, Disposición N° 70/2023.",
     [("Disposición 900/2021", "43", ""), ("Disposición 70/2023", "11", "")]),
    ("G", f"El artículo 7 {UNICO}.", [("Disposición 70/2023", "7", "")]),
    ("H", "El artículo 3 del contrato se rige por lo dispuesto en el Decreto 310/2018.", []),
    ("I", "Pliego Único de Bases y Condiciones Generales (Disposición 70/2023), artículo 7 "
          "inciso d).", []),
    ("J", f"El artículo 7 {UNICO} y el artículo 12 del presente pliego.",
     [("Disposición 70/2023", "7", "")]),
    ("J2", "El artículo 12 de este pliego y la Disposición 70/2023.", []),
    ("J3", "El artículo 12 del pliego y la Disposición 70/2023.", []),
    ("K", "El artículo 4 de la circular y el Decreto 310/2018.", []),
    ("K2", "El artículo 4 de la oferta presentada conforme el Decreto 310/2018.", []),
])
def test_forms_of_the_single_tender_document_and_the_bridge(name, text, expected):
    """REQ-238: las citas al Pliego Único aprobado por una disposición salen asociadas a esa
    disposición; la referencia interna («presente pliego», «contrato», «circular», «oferta») no,
    y la norma escrita antes del artículo (I) no está cubierta."""
    assert keys(text) == [(n, a, i) for n, a, i in expected]


def test_effective_from_is_enforced(make_norm, make_document, make_reading):
    """REQ-238 (H-467-4): un documento que rige desde después de la fecha no cuenta; desde ese día,
    sí."""
    norm = make_norm(norm_type="decreto", number="4100", year=2005)
    make_reading(make_document(norm, effective_from=date(2022, 1, 1)),
                 [("art-2", "ARTICULO 2.- Dos.")])
    assert resolve("art. 2 del Decreto 4100/2005", on=date(2021, 12, 31))[0]["estado"] == (
        nc.NORMA_NO_CARGADA)
    assert resolve("art. 2 del Decreto 4100/2005", on=date(2022, 1, 1))[0]["estado"] == nc.RESUELTA


def test_punto_without_the_unit_is_inciso_no_hallado(base):
    """REQ-238 (H-467-3): «punto g)» se trata como inciso; si no existe, se asocia el artículo."""
    [entry] = resolve("El punto g) del artículo 7 del Decreto 1100/2000")
    assert (entry["inciso"], entry["estado"]) == ("g", nc.INCISO_NO_HALLADO)


# --- Formas del pliego del piloto (estructuras de palabras reales, normas y frases inventadas) ------

R = "Disposición 500/2020"
P = "Disposición 70/2023"


@pytest.mark.parametrize("name, text, expected", [
    ("a", "Conforme los Artículos 38 párrafo octavo, 63 y 64 inciso a) del Anexo de la Disposición "
          "N° 500/2020 (ORG).",
     [(R, "38", ""), (R, "63", ""), (R, "64", "a")]),
    ("b", "Conforme los Artículos 38 párrafo octavo, 63 y 64 inciso a) del Anexo de la Disposición "
          "N° 500/2020 (ORG), del punto 8 del Anexo I de la Disposición N° 9/2022 (OTRO),y del "
          "artículo 7° inciso m) del Pliego Único de Bases y Condiciones Generales aprobado por "
          "Disposición N° 70/2023 (OTRO) sus complementarias.",
     [(R, "38", ""), (R, "63", ""), (R, "64", "a"), (P, "7", "m")]),
    ("c", "Lo previsto por el artículo 7, inciso m), párrafo octavo del Anexo I de la Disposición "
          "N° 70/2023 (OTRO) sus complementarias.", [(P, "7", "m")]),
    ("d1", "Según el artículo 43 del Anexo aprobado por la Disposición N° 500/2020 (ORG) y del "
           "artículo 11 del Pliego Único de Bases y Condiciones Generales aprobado por la "
           "Disposición N° 70/2023 (OTRO) ) sus complementarias.",
     [(R, "43", ""), (P, "11", "")]),
    ("d2", "Lo establecido en la artículo 18, inciso e), del Anexo al Régimen General aprobado por "
           "la Disposición Nº 500/2020 (ORG).", [(R, "18", "e")]),
    ("e", "Y en el artículo 32, tercer párrafo, del Anexo I de la Disposición N° 80/2024 (OTRO).",
     [("Disposición 80/2024", "32", "")]),
    ("f", "Con los artículos 16, inciso b), las condiciones de habilidad establecidas en el "
          "artículo 17, no estar comprendidos en las causales previstas en los artículos 18 y 19, "
          "del Anexo al Régimen General aprobado por la Disposición N° 500/2020 (ORG), y cumplir "
          "lo demás.",
     [(R, "16", "b"), (R, "17", ""), (R, "18", ""), (R, "19", "")]),
    ("f2", "El artículo 3 del contrato y la oferta se rigen por el Decreto 310/2018.", []),
    ("f3", "El artículo 3 del contrato y el artículo 7 del Decreto 310/2018.",
     [("Decreto 310/2018", "7", "")]),
    ("f4", "El artículo 3 y el artículo 4 de la Ley 100/2010, además del Decreto 310/2018.",
     [("Ley 100/2010", "3", ""), ("Ley 100/2010", "4", "")]),
    ("f5", "El artículo 3, lo que fuere, y la Ley 100/2010 sin más y el artículo 5 del "
           "Decreto 310/2018.", [("Decreto 310/2018", "5", "")]),
    ("g", "Los incisos b), c), f) a l) del Artículo 18 de la Disposición N°500/2020 (ORG).",
     [(R, "18", "")]),
])
def test_forms_of_the_real_tender_text(name, text, expected):
    """REQ-238: lista con complementos por elemento, el punto del Anexo que no es un artículo, el
    párrafo tras el inciso o entre comas, «aprobado por la», «Anexo al Régimen General», el «)»
    de más y el artículo huérfano que hereda la norma del siguiente de su oración (sin otra norma en
    el medio y sin «de/del …» que lo ate a otro documento)."""
    assert keys(text) == [(n, a, i) for n, a, i in expected]


D = "Decreto 310/2018"


@pytest.mark.parametrize("text", [
    "Presentar el artículo 5 la circular y el artículo 7 del Decreto 310/2018.",
    "Ver art. 5 N.º 2/2020 de la circular; art. 7 de la Ley 25.164/99.",
    "El artículo 5; la cláusula 9 del PBCP; el artículo 7 del Decreto 310/2018.",
    "Ver artículo 5 ley 25 y artículo 7 del Decreto 310/2018.",
    "Ver art. 5 Ley General; art. 7 del Decreto 310/2018.",
    "Ver art. 6 manual de procedimientos y artículo 7 del Decreto 310/2018.",
    "Ver art. 5 en la Licitación Nro. 4/2024, art. 7 de la Ley 25.164/99.",
    "Ver el artículo 5, la circular 3 y el artículo 7 del Decreto 310/2018.",
    "Ver el artículo 5, el contrato y el artículo 7 del Decreto 310/2018.",
    "Ver el artículo 5, la oferta presentada, y el artículo 7 del Decreto 310/2018.",
    "Ver el artículo 5, lo previsto en el presente pliego y el artículo 7 del Decreto 310/2018.",
    "Ver el artículo 5, la resolución 12 y el artículo 7 del Decreto 310/2018.",
    "Ver el artículo 5, de la ficha, y el artículo 7 del Decreto 310/2018.",
])
def test_orphan_does_not_inherit_a_foreign_norm(text):
    """REQ-238 (H-467-5): sin coma o «y» justo después, con «;», con otro documento o norma
    en el medio, o con «de/del», el artículo huérfano no hereda: solo sale el que tiene su norma."""
    assert [k[1] for k in keys(text)] == ["7"]


def test_orphan_inheritance_does_not_cross_a_sentence():
    """REQ-238: la herencia es dentro de la oración: un artículo de la oración anterior no hereda."""
    assert keys("Ver el artículo 5, y más cosas. Además el artículo 7 del Decreto 310/2018.") == [
        (D, "7", "")]


def test_orphan_inheritance_respects_the_maximum_distance():
    """REQ-238: hasta `MAX_ORPHAN_SPAN` caracteres hereda; más allá, no."""
    def text(words):
        return "Ver el artículo 5, " + "palabra " * words + "y el artículo 7 del Decreto 310/2018."

    near, far = text(55), text(70)
    assert len(near) < nc.MAX_ORPHAN_SPAN + 60 and len(far) > nc.MAX_ORPHAN_SPAN + 60
    assert [k[1] for k in keys(near)] == ["5", "7"]
    assert [k[1] for k in keys(far)] == ["7"]
