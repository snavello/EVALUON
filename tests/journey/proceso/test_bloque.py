"""Confirmar en conjunto, por oferta, los puntos que el sistema propone «Cumple» o «No aplica» con
fundamento y todavía no tienen su decisión (feature 027, T-383; REQ-204; P3, P6).

Servicio (`review.confirm_many`) y pantalla (la franja del Cuadro y la lista de cada oferta). Los
resultados y las citas se guardan directo, sin el modelo; todo el material es inventado (P4)."""

import re
from types import SimpleNamespace
from unittest import mock

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from evaluon.accounts.permissions import RoleRejected
from evaluon.assessment import models as am
from evaluon.assessment import not_applicable
from evaluon.assessment.absence import RULE as ABSENCE_RULE
from evaluon.assessment.services import review
from evaluon.audit.models import AuditEvent, EventType
from evaluon.audit.models import Outcome as EventOutcome
from evaluon.journey import cuenta as cuentas
from evaluon.journey import memo, por_hacer
from tests.accounts.test_session import TEST_PASSWORD
from tests.assessment.test_matrix import add_run
from tests.assessment.test_result_fundamento import make_portal_item
from tests.journey.proceso.conftest import caso_varios_en_curso  # noqa: F401  (fixture)
from tests.journey.proceso.test_cuadro import entrar, url_de

pytestmark = pytest.mark.django_db

ND = am.Outcome.NO_DETERMINADO


def _filas(procedure):
    """Los requisitos formales y económicos de la matriz, en orden (como `armar_varios_en_curso`)."""
    rows = procedure.matrix_versions.get(number=1).requirements.order_by("number")
    return [r for r in rows if r.category != "tecnico"], [r for r in rows if r.category == "tecnico"]


def _otro(caso, offer, requirement, outcome, *, facts=None, cita=None):
    """Una evaluación nueva de `offer` con un solo resultado, el vigente de ese requisito. `cita`:
    `None` (sin fundamento), `"oferta"` (la de siempre) o `"portal"`."""
    add_run(caso.user, caso.procedure, offer, {})
    run = am.Run.objects.filter(offer=offer).order_by("-number").first()
    result = am.Result.objects.create(
        run=run, offer=offer, requirement=requirement, outcome=outcome,
        exigence=am.Exigence.CONDICION, explanation="Lo dice el texto.", facts=facts or {})
    if cita == "oferta":
        reading = offer.documents.first().readings.get()
        am.Citation.objects.create(
            result=result, order=1, kind=am.CitationKind.OFERTA, document=reading.document,
            reading=reading, page=1, char_start=0, char_end=10, text=reading.canonical_text[:10])
    elif cita == "portal":
        am.Citation.objects.create(
            result=result, order=1, kind=am.CitationKind.PORTAL,
            portal_item=make_portal_item(caso.procedure, caso.user),
            portal_kind=am.PortalKind.GARANTIA, label="Portal: acta de apertura",
            text="Garantía: tipo inventado, monto 1000.00")
    return result


def _vigentes(offer, outcome=am.Outcome.CUMPLE):
    """Los resultados vigentes de `offer` con ese resultado, por requisito."""
    from evaluon.assessment.services import evaluate
    found = evaluate.current_results([offer])
    return [r for (_, _), r in sorted(found.items(), key=lambda kv: kv[1].requirement.number)
            if r.outcome == outcome]


@pytest.fixture
def caso(caso_varios_en_curso):  # noqa: F811
    """Oferta A con 3 «Cumple» con cita; oferta B con 2 «Cumple» con cita. Además, sobre la B:
    un «Cumple» sin fundamento, un «No aplica» por regla, un «Cumple» por ausencia y un «Cumple»
    con un dato del Portal (cada uno, el resultado vigente de un requisito que era una duda)."""
    base = caso_varios_en_curso
    a, b = base.offers
    formales, tecnicas = _filas(base.procedure)
    sin = _otro(base, b, formales[0], am.Outcome.CUMPLE)
    na = _otro(base, b, formales[1], am.Outcome.CUMPLE,
               facts={"aplica": False, "regla": not_applicable.GUARANTEE_RULE})
    ausencia = _otro(base, b, formales[2], am.Outcome.CUMPLE, facts={"regla": ABSENCE_RULE})
    portal = _otro(base, b, formales[3], am.Outcome.CUMPLE, cita="portal")
    return SimpleNamespace(
        procedure=base.procedure, user=base.user, a=a, b=b, formales=formales, tecnicas=tecnicas,
        a_cumple=_vigentes(a), b_con_cita=[r for r in _vigentes(b)
                                           if r.pk not in (sin.pk, na.pk, ausencia.pk, portal.pk)],
        sin=sin, na=na, ausencia=ausencia, portal=portal)


def _ids(*results):
    return [r.pk for r in results]


def _detalle(event):
    """El detalle de un hecho sin lo propio de cada punto ni del bloque, para compararlos."""
    return {k: v for k, v in event.detail.items()
            if k not in ("result", "requirement", "block", "block_points")}


# --- El servicio ------------------------------------------------------------------------------------


def test_confirmar_n_puntos_deja_n_decisiones_iguales_a_las_individuales(caso):
    """REQ-204: confirmar N puntos en bloque deja N decisiones y N hechos de auditoría, cada uno con
    su usuario y su hora, iguales campo por campo a los de confirmar de a uno (más el dato de que
    vino de un bloque, y de cuántos puntos)."""
    primero, *resto = caso.a_cumple
    assert len(resto) == 2
    solo = review.confirm(caso.user, primero.pk)
    hecho = review.confirm_many(caso.user, _ids(*resto), offer_id=caso.a.pk)
    assert hecho.count == 2 and len(hecho.decided) == 2
    decisiones = am.Decision.objects.filter(result__in=resto)
    assert decisiones.count() == 2
    assert AuditEvent.objects.filter(event_type=EventType.EVAL_DECISION,
                                     outcome=EventOutcome.OK).count() == 3
    comparacion = []
    for hecha in decisiones:
        for campo in ("action", "outcome_after", "note", "user_id"):
            comparacion.append((campo, getattr(hecha, campo), getattr(solo.decision, campo)))
            assert getattr(hecha, campo) == getattr(solo.decision, campo), campo
        assert hecha.at is not None and hecha.user == caso.user
        assert hecha.event_id and hecha.event_id != solo.decision.event_id
        ev, ev_solo = AuditEvent.objects.get(pk=hecha.event_id), solo.event
        for campo in ("event_type", "outcome", "channel", "user_id"):
            comparacion.append(("evento." + campo, getattr(ev, campo), getattr(ev_solo, campo)))
            assert getattr(ev, campo) == getattr(ev_solo, campo), campo
        assert _detalle(ev) == _detalle(ev_solo)
        assert ev.detail["result"] == hecha.result_id and ev.detail["block"] is True
        assert ev.detail["block_points"] == 2
        assert "block" not in ev_solo.detail
    print("\nCOMPARACION", comparacion[:8], "\nDETALLE bloque:",
          AuditEvent.objects.get(pk=decisiones[0].event_id).detail,
          "\nDETALLE individual:", solo.event.detail)
    for result in caso.a_cumple:
        assert review.state_of(result) == "confirmado"


def test_sin_el_permiso_no_confirma_ninguno(caso, operator_user, no_commission_user):
    """REQ-204: quien no puede confirmar de a uno (operador, sin rol) no confirma en bloque: ningún
    punto queda decidido y el rechazo queda registrado."""
    for user in (operator_user, no_commission_user):
        with pytest.raises(RoleRejected):
            review.confirm_many(user, _ids(*caso.a_cumple), offer_id=caso.a.pk)
    assert not am.Decision.objects.exists()
    assert AuditEvent.objects.filter(event_type=EventType.REJECTED).count() >= 2


def _no_confirma(caso, results, texto, offer=None):
    """Pedir `results` junto con los tres confirmables de la A se rechaza, dice cuál y por qué, y
    no queda ninguna decisión ni hecho de decisión OK."""
    with pytest.raises(review.ReviewRefused) as error:
        review.confirm_many(caso.user, _ids(*caso.a_cumple, *results),
                            offer_id=(offer or caso.a).pk)
    assert texto in str(error.value), str(error.value)
    assert not am.Decision.objects.exists()
    assert not AuditEvent.objects.filter(event_type=EventType.EVAL_DECISION,
                                         outcome=EventOutcome.OK).exists()
    return error.value


def test_un_punto_ya_decidido_no_se_confirma_aunque_se_pida(caso):
    """REQ-204: con un punto que la Comisión ya decidió en el pedido no se confirma NINGUNO."""
    review.confirm(caso.user, caso.a_cumple[0].pk)
    with pytest.raises(review.ReviewRefused) as error:
        review.confirm_many(caso.user, _ids(*caso.a_cumple), offer_id=caso.a.pk)
    assert "ya tiene una decisión" in str(error.value)
    assert am.Decision.objects.count() == 1


def test_un_cumple_sin_fundamento_no_se_confirma(caso):
    """REQ-204: «Cumple» sin cita, sin dato del Portal y sin regla no es confirmable en bloque."""
    error = _no_confirma(caso, [caso.sin], "no tiene una cita de la oferta", offer=caso.b)
    assert error.reason == "block_refused"


def test_lo_que_no_es_cumple_ni_no_aplica_no_se_confirma(caso):
    """REQ-204: un «No cumple» y un «No determinado» del pedido frenan todo."""
    no_cumple = _vigentes(caso.a, am.Outcome.NO_CUMPLE)[0]
    _no_confirma(caso, [no_cumple], "no propone «Cumple» ni «No aplica»")
    duda = _vigentes(caso.a, ND)[0]
    _no_confirma(caso, [duda], "no propone «Cumple» ni «No aplica»")


def test_un_punto_tecnico_que_espera_el_informe_no_se_confirma(caso):
    """REQ-204: un «Cumple» de una fila técnica por renglón (la decide el ok del informe) no es
    confirmable en bloque, aunque tenga cita."""
    tecnico = _otro(caso, caso.a, caso.tecnicas[0], am.Outcome.CUMPLE, cita="oferta")
    assert review.block_checks([tecnico])[tecnico.pk].reason == "technical_row"
    _no_confirma(caso, [tecnico], "informe técnico")


def test_un_resultado_reemplazado_no_se_confirma(caso):
    """REQ-204: un resultado que una evaluación más nueva reemplazó no es el vigente."""
    viejo = caso.a_cumple[0]
    _otro(caso, caso.a, viejo.requirement, am.Outcome.CUMPLE, cita="oferta")
    with pytest.raises(review.ReviewRefused) as error:
        review.confirm_many(caso.user, [viejo.pk], offer_id=caso.a.pk)
    assert "evaluación más nueva" in str(error.value)
    assert not am.Decision.objects.exists()
    assert review.block_checks([viejo])[viejo.pk].reason == "replaced"


def test_ids_de_otra_oferta_o_inexistentes_se_rechazan(caso):
    """REQ-204: un id de otra oferta (o de otro procedimiento) o que no existe se rechaza y no se
    confirma ninguno; un pedido vacío o mal formado, también."""
    ajeno = caso.b_con_cita[0]
    with pytest.raises(review.ReviewRefused) as error:
        review.confirm_many(caso.user, _ids(*caso.a_cumple, ajeno), offer_id=caso.a.pk)
    assert "no es de esta oferta" in str(error.value)
    for pedido in ([], [99999999], ["x"], [""]):
        with pytest.raises(review.ReviewRefused):
            review.confirm_many(caso.user, pedido, offer_id=caso.a.pk)
    with pytest.raises(review.ReviewRefused):
        review.confirm_many(caso.user, _ids(*caso.a_cumple), offer_id=99999999)
    assert not am.Decision.objects.exists()


def test_una_falla_a_mitad_de_camino_no_deja_decisiones_a_medias(caso):
    """REQ-204, P6: si el registro del segundo punto falla, no queda ninguna decisión ni ningún
    hecho de los demás (una sola transacción)."""
    real = review.audit.record
    llamadas = []

    def falla_en_la_segunda(*args, **kwargs):
        llamadas.append(1)
        if len(llamadas) == 2:
            raise RuntimeError("falla simulada")
        return real(*args, **kwargs)

    with mock.patch.object(review.audit, "record", side_effect=falla_en_la_segunda):
        with pytest.raises(RuntimeError):
            review.confirm_many(caso.user, _ids(*caso.a_cumple), offer_id=caso.a.pk)
    assert len(llamadas) == 2
    assert not am.Decision.objects.exists()
    assert not AuditEvent.objects.filter(event_type=EventType.EVAL_DECISION,
                                         outcome=EventOutcome.OK).exists()
    for result in caso.a_cumple:
        assert review.state_of(result) == "propuesto"


def test_confirman_el_no_aplica_la_regla_y_el_dato_del_portal(caso):
    """REQ-204: se confirman en bloque el «No aplica» con su regla, el «Cumple» por ausencia (regla)
    y el «Cumple» con un dato del Portal, además de los que tienen cita de la oferta."""
    pedido = [*caso.b_con_cita, caso.na, caso.ausencia, caso.portal]
    hecho = review.confirm_many(caso.user, _ids(*pedido), offer_id=caso.b.pk)
    assert hecho.count == 5
    assert {review.state_of(r) for r in pedido} == {"confirmado"}
    assert review.state_of(caso.sin) == "propuesto"


# --- La pantalla ------------------------------------------------------------------------------------


def _bloque_url(caso, offer):
    return reverse("expedientes:cuadro_bloque", args=[caso.procedure.pk, offer.pk])


def _franja(html):
    found = re.search(r'<div class="cu-bloque".*?</div>', html, re.S)
    return found.group(0) if found else ""


def _texto(html):
    """El texto visible de la página, con los espacios de las etiquetas quitados antes de la puntuación."""
    return re.sub(r"\s+([.,;:])", r"\1", " ".join(re.sub(r"<[^>]+>", " ", html).split()))


def _botones(html):
    return re.findall(r'<a class="btn secundario" href="[^"]+">([^<]+)</a>', _franja(html))


def test_la_franja_y_los_botones_aparecen_solo_con_puntos_confirmables(client, caso):
    """REQ-204: arriba del Cuadro, debajo de los filtros, un botón por oferta con puntos
    confirmables: «Oferta N · X puntos»."""
    entrar(client, caso.user)
    html = client.get(url_de(caso.procedure)).content.decode()
    assert _botones(html) == ["Oferta 1 · 3 puntos", "Oferta 2 · 5 puntos"]
    franja = _franja(html)
    assert ("Los puntos que el sistema propone «Cumple» o «No aplica» con fundamento y todavía "
            "no tienen su decisión:") in re.sub(r"<[^>]+>", "", franja)
    assert html.index('class="cu-filtros"') < html.index('class="cu-bloque"') < html.index(
        'class="cu-scroll"')
    assert f'href="{_bloque_url(caso, caso.a)}"' in franja


def test_sin_puntos_confirmables_no_hay_franja(client, caso):
    """REQ-204: la oferta sin puntos confirmables no tiene botón y, si ninguna tiene, no hay franja."""
    review.confirm_many(caso.user, _ids(*caso.a_cumple), offer_id=caso.a.pk)
    entrar(client, caso.user)
    assert _botones(client.get(url_de(caso.procedure)).content.decode()) == ["Oferta 2 · 5 puntos"]
    review.confirm_many(caso.user, _ids(*caso.b_con_cita, caso.na, caso.ausencia, caso.portal),
                        offer_id=caso.b.pk)
    html = client.get(url_de(caso.procedure)).content.decode()
    assert "cu-bloque" not in html and "Confirmar en conjunto" not in html


def test_quien_no_puede_confirmar_no_ve_la_franja_ni_la_lista(client, caso, operator_user,
                                                                read_user):
    """REQ-204: «solo la puede usar quien hoy puede confirmar un punto»: el operador y el usuario de
    lectura no ven la franja; la lista les responde 403 y nada se confirma."""
    for usuario in (operator_user, read_user):
        otro = Client()
        assert otro.login(username=usuario.username, password=TEST_PASSWORD)
        assert "cu-bloque" not in otro.get(url_de(caso.procedure)).content.decode()
        assert otro.get(_bloque_url(caso, caso.a)).status_code == 403
        assert otro.post(_bloque_url(caso, caso.a),
                         {"resultado": _ids(*caso.a_cumple)}).status_code == 403
    assert not am.Decision.objects.exists()


def test_la_lista_dice_a_cuantos_puntos_se_aplica_y_get_no_confirma(client, caso):
    """REQ-204: la lista de la oferta: encabezado, «Se aplica a X puntos», el texto, una casilla
    tildada por punto con el requisito, su punto del pliego, la opinión y el fundamento, el enlace
    «ver el punto»; al pie «Confirmar los X puntos», «Cancelar» y la frase. GET no confirma."""
    entrar(client, caso.user)
    response = client.get(_bloque_url(caso, caso.b))
    assert response.status_code == 200
    html = response.content.decode()
    texto = _texto(html)
    assert f"Confirmar en conjunto · Oferta {caso.b.number} ({caso.b.bidder})" in texto
    assert "Se aplica a 5 puntos." in texto
    assert ("Son los que el sistema propone «Cumple» o «No aplica» con fundamento y todavía no "
            "tienen su decisión. Cada punto queda registrado a su nombre, con fecha y hora, igual "
            "que si lo confirmara de a uno. Destilde lo que prefiera mirar aparte.") in texto
    assert len(re.findall(r'<input type="checkbox" name="resultado" value="\d+"[^>]* checked>', html)) == 5
    assert 'name="csrfmiddlewaretoken"' in html and 'method="post"' in html
    assert "Confirmar los 5 puntos" in html and "Cancelar" in html
    assert "La decisión es suya: el sistema no confirma nada solo." in texto
    assert html.count("ver el punto") == 5
    assert "Archivo «oferta.pdf», página 1: «" in texto            # la cita de la oferta
    assert "Dato del Portal de Compras: «Garantía: tipo inventado, monto $ 1.000,00»" in texto
    assert "No aplica" in texto and "la oferta eligió otra forma de garantía" in texto
    assert "ningún documento leído lo contradice" in texto           # la regla de la ausencia
    assert "punto " in texto                                         # el punto del pliego
    assert not am.Decision.objects.exists()


def test_post_confirma_los_tildados_y_el_destildado_queda_por_decidir(client, caso):
    """REQ-204: el punto destildado no se confirma; el mensaje dice cuántos, quién y cuándo; las
    cuentas (por decidir, filtros, botón) reflejan el cambio."""
    entrar(client, caso.user)
    antes = _por_decidir(caso)
    propuestos = _propuestos(caso)
    tildados = caso.a_cumple[:2]
    response = client.post(_bloque_url(caso, caso.a), {"resultado": _ids(*tildados)}, follow=True)
    assert response.status_code == 200
    hechas = list(am.Decision.objects.order_by("pk"))
    assert [d.result_id for d in hechas] == [r.pk for r in tildados]
    assert review.state_of(caso.a_cumple[2]) == "propuesto"
    when = timezone.localtime(max(d.at for d in hechas)).strftime("%d/%m/%Y %H:%M")
    html = response.content.decode()
    texto = _texto(html)
    nombre = caso.user.username
    assert (f"2 puntos de la oferta {caso.a.number} confirmados por {nombre} · {when}. Cada uno "
            "quedó registrado por separado y se puede corregir.") in texto
    assert _por_decidir(caso) == antes - 2
    assert _botones(html) == ["Oferta 1 · 1 punto", "Oferta 2 · 5 puntos"]
    assert f"Propuestos por el sistema, sin confirmar ({propuestos - 2})" in html


def _propuestos(caso):
    """Los puntos que el sistema propone y la Comisión no confirmó, de la cuenta única."""
    with memo.scope():
        return cuentas.of_procedure(caso.user, caso.procedure).propuestos


def _por_decidir(caso):
    with memo.scope():
        return por_hacer.de(memo.matrix_page(caso.user, caso.procedure.pk)).por_decidir


def test_el_servidor_no_confia_en_los_ids_del_formulario(client, caso):
    """REQ-204: un id de más (uno ya decidido, otro sin fundamento, otro de otra oferta) frena todo:
    no se confirma ninguno y el mensaje dice cuál."""
    entrar(client, caso.user)
    review.confirm(caso.user, caso.a_cumple[0].pk)
    url = _bloque_url(caso, caso.a)
    for de_mas in (caso.a_cumple[0], caso.sin, caso.b_con_cita[0]):
        response = client.post(url, {"resultado": _ids(*caso.a_cumple[1:], de_mas)}, follow=True)
        assert response.status_code == 200
        assert "No se confirmó ningún punto" in response.content.decode()
    assert am.Decision.objects.count() == 1


def test_sin_ningun_tilde_no_se_confirma_nada(client, caso):
    """REQ-204: destildar todo y confirmar no hace nada y lo dice."""
    entrar(client, caso.user)
    response = client.post(_bloque_url(caso, caso.a), {}, follow=True)
    assert "Elija al menos un punto" in response.content.decode()
    assert not am.Decision.objects.exists()


def test_el_post_sin_csrf_se_rechaza(caso):
    """REQ-204: el formulario lleva su CSRF; un POST sin él se rechaza y no confirma nada."""
    cliente = Client(enforce_csrf_checks=True)
    assert cliente.login(username=caso.user.username, password=TEST_PASSWORD)
    response = cliente.post(_bloque_url(caso, caso.a), {"resultado": _ids(*caso.a_cumple)})
    assert response.status_code == 403
    assert not am.Decision.objects.exists()


def test_oferta_ajena_o_inexistente_da_404(client, caso):
    """REQ-204: una oferta que no es del procedimiento no tiene lista."""
    entrar(client, caso.user)
    assert client.get(reverse("expedientes:cuadro_bloque",
                              args=[caso.procedure.pk, 99999999])).status_code == 404


def test_una_oferta_sin_puntos_muestra_que_no_queda_nada(client, caso):
    """REQ-204: la lista de una oferta sin puntos confirmables lo dice y no ofrece confirmar."""
    review.confirm_many(caso.user, _ids(*caso.a_cumple), offer_id=caso.a.pk)
    entrar(client, caso.user)
    html = client.get(_bloque_url(caso, caso.a)).content.decode()
    assert "No quedan puntos para confirmar en conjunto" in html
    assert 'name="resultado"' not in html and "Confirmar los" not in html


def test_la_confirmacion_individual_sigue_igual(client, caso):
    """REQ-204: la confirmación de a uno (misma ruta de siempre) no cambia."""
    entrar(client, caso.user)
    punto = caso.a_cumple[0]
    ruta = reverse("expedientes:s4_decidir", args=[caso.procedure.pk, punto.pk])
    assert client.post(ruta, {"action": "confirmar"}).status_code == 302
    assert review.state_of(punto) == "confirmado"
    assert am.Decision.objects.count() == 1


def test_el_mismo_post_dos_veces_no_duplica_nada(client, caso):
    """REQ-204: el doble envío del formulario: el primer POST deja sus N decisiones y el segundo se
    rechaza (los puntos ya tienen decisión) sin duplicar decisiones ni hechos de auditoría."""
    entrar(client, caso.user)
    url, datos = _bloque_url(caso, caso.a), {"resultado": _ids(*caso.a_cumple)}
    assert client.post(url, datos).status_code == 302
    segundo = client.post(url, datos, follow=True)
    assert "No se confirmó ningún punto" in segundo.content.decode()
    assert am.Decision.objects.count() == 3
    assert AuditEvent.objects.filter(event_type=EventType.EVAL_DECISION,
                                     outcome=EventOutcome.OK).count() == 3


def test_una_oferta_de_otro_procedimiento_da_404_y_no_escribe(client, caso):
    """REQ-204: pedir la lista o confirmar con una oferta de otro procedimiento da 404 y no
    guarda nada; tampoco con el id de un resultado de la oferta ajena."""
    from evaluon.tenders.services import procedures as tender_procedures
    from tests.offers.conftest import make_offer
    otro = tender_procedures.register_procedure(
        caso.user, number="OTRO-SINTETICO-1", procedure_type=caso.procedure.procedure_type,
        subject="Otro procedimiento inventado",
        authorization_date=caso.procedure.authorization_date, channel="command").procedure
    ajena = make_offer(otro, caso.user, "Oferente Ajeno Sintético",
                       {"oferta.pdf": ["Texto inventado de la oferta ajena."]})
    entrar(client, caso.user)
    antes = AuditEvent.objects.count()
    url = reverse("expedientes:cuadro_bloque", args=[caso.procedure.pk, ajena.pk])
    assert client.get(url).status_code == 404
    assert client.post(url, {"resultado": _ids(*caso.a_cumple)}).status_code == 404
    assert not am.Decision.objects.exists()
    assert AuditEvent.objects.filter(event_type=EventType.EVAL_DECISION).count() == 0
    assert AuditEvent.objects.count() == antes
