"""Prueba de punta a punta de la segunda lectura, por las vistas, sin red (T-433; REQ-215, REQ-216,
REQ-217, REQ-218, REQ-220, REQ-221).

Un evaluador pide «Ver qué saldría» (la clasificación la hace el manejador real con el doble del
modelo local), mira la lista, quita un archivo, autoriza; el pedido de cola lo atiende el manejador
real contra el doble del proveedor (`fake_external`); las propuestas aparecen en el punto; el
evaluador acepta una y rechaza otra; y `medir_relectura` sobre ese procedimiento da 0 archivos que
salieron y no debían. Sin autorizar, 0 hechos `external_request`. Todo inventado (P4).
"""

import re
from io import StringIO
from types import SimpleNamespace

import pytest
from django.core.management import call_command
from django.urls import reverse

from evaluon.accounts import permissions
from evaluon.assessment import models as am
from evaluon.assessment.services import review
from evaluon.audit.models import AuditEvent, EventType
from evaluon.second_pass import classify, request
from evaluon.second_pass import models as sp
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.conftest import TEST_PASSWORD
from tests.offers.conftest import make_offer
from tests.second_pass.points_case import save_results
from tests.second_pass.test_classify import MARKERS, model  # noqa: F401 - el doble del motor local
from tests.second_pass.test_request import reply

pytestmark = pytest.mark.django_db

ECON = ("Propuesta económica inventada ZORVANTIQ: renglón uno, resma de papel A4 de quinientas hojas, "
        "cien unidades, precio unitario de tres mil pesos por unidad.")
TECH = ("Documentación técnica inventada QUELTRIVAX: papel blanco de quinientas hojas por paquete, "
        "gramaje setenta y cinco, certificación de origen del fabricante.")
TAX = ("CONSTANCIA INVENTADA MORDALIEN de inscripción impositiva. Situación: al día, domicilio fiscal "
       "electrónico constituido en la ciudad de prueba, sin deudas exigibles.")
IDENT = ("DOCUMENTO DE IDENTIDAD INVENTADO FARNOVEX. Apellido: Prueba. Nombre: Persona. Número de "
         "documento de relleno, domicilio y fecha de nacimiento ficticios.")
SHEET = ("Hoja de compliance inventada TRUNDLEMOR, declaración jurada del oferente sobre integridad, "
         "conflicto de intereses y ausencia de sanciones vigentes.")
REPORT = ("Informe técnico del área inventado BLIVANTOR: renglón uno apto, cumple con las "
          "especificaciones del pliego en todos sus puntos.")
AMBIGUOUS = ("Nota inventada GRELDIVOX de contenido ambiguo: se menciona una constancia sin indicar de "
             "qué se trata ni quién la emite, sin fechas.")
OTHER = ("Propuesta inventada de la otra oferta OMEGAOTRA: cotiza el renglón uno a cuatro mil pesos "
         "por unidad, con entrega en diez días corridos.")
TOKENS = {"econ": "ZORVANTIQ", "tech": "QUELTRIVAX", "tax": "MORDALIEN", "ident": "FARNOVEX",
          "sheet": "TRUNDLEMOR", "report": "BLIVANTOR", "ambiguous": "GRELDIVOX", "other": "OMEGAOTRA"}


@pytest.fixture
def e2e(matrix, evaluator_user, operator_user, fake_external, model):  # noqa: F811
    """Dos ofertas inventadas con cinco puntos para la segunda lectura (tres en la A, dos en la B)."""
    procedure = matrix.procedure
    rows = list(procedure.matrix_versions.get(number=1).requirements.order_by("number"))
    technical = [r for r in rows if r.category == "tecnico"]
    f = [r for r in rows if r.category != "tecnico"][:6]
    a = make_offer(procedure, evaluator_user, "Oferente A inventado", {
        "economica.pdf": [ECON], "tecnica.pdf": [TECH], "tributaria.pdf": [TAX],
        "identidad.pdf": [IDENT], "hoja.pdf": [SHEET], "informe.pdf": [REPORT],
        "ambigua.pdf": [AMBIGUOUS]},
        kinds={"economica.pdf": "economica", "tecnica.pdf": "tecnica", "hoja.pdf": "compliance",
               "informe.pdf": "informe_tecnico"})
    b = make_offer(procedure, evaluator_user, "Oferente B inventado", {"propuesta.pdf": [OTHER]},
                   kinds={"propuesta.pdf": "economica"})
    nd, doubt = am.Outcome.NO_DETERMINADO, am.Doubt
    ok = am.Outcome.CUMPLE
    save_results(evaluator_user, procedure, a, {
        f[0]: (nd, doubt.DUDA, {}), f[1]: (nd, doubt.NO_SE_PUDO_EVALUAR, {}), f[2]: (ok, "", {}),
        f[3]: (ok, "", {}), f[4]: (ok, "", {}), f[5]: (nd, doubt.SIN_CORROBORAR, {}),
        **{r: (nd, doubt.PENDIENTE_INFORME_TECNICO, {}) for r in technical}})
    save_results(evaluator_user, procedure, b, {
        f[0]: (nd, doubt.DUDA, {}), f[1]: (nd, doubt.DUDA, {}), f[2]: (ok, "", {}),
        f[3]: (ok, "", {}), f[4]: (ok, "", {}), f[5]: (ok, "", {}),
        **{r: (nd, doubt.PENDIENTE_INFORME_TECNICO, {}) for r in technical}})
    # La nota ambigua: el control local no sabe qué es.
    model.on_control = lambda pages, number: (
        {kind: "no_se" for kind in classify.EXCLUDED} if TOKENS["ambiguous"] in pages else None)
    fake_external.enable("relectura")
    return SimpleNamespace(procedure=procedure, user=evaluator_user, operator=operator_user, a=a, b=b,
                           f=f, documents={d.file_name: d for d in a.documents.all()},
                           fake=fake_external)


def plain(html):
    import html as htmllib
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", html)).split())


def external_count():
    return AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count()


def section(client, case, query=""):
    text = client.get(reverse("expedientes:evaluacion", args=[case.procedure.pk]) + query).content.decode()
    start = text.index('id="d-segunda-lectura"')
    ends = [text.find(mark, start + 10) for mark in ('class="inline-detail"', 'id="seccion-detalle"')]
    return text[start:min(e for e in ends if e > 0)]


def block_of(html):
    marker = 'aria-label="Segunda lectura con un modelo externo (propuesta)"'
    start = html.find(marker)
    return "" if start < 0 else html[html.rfind("<section", 0, start):html.index("</section>", start)]


def test_the_whole_path_by_the_screens_sends_only_what_the_evaluator_saw(e2e, client):
    """REQ-216 a REQ-220: de «Ver qué saldría» a aceptar y rechazar, por las vistas y los manejadores
    reales; sin autorizar no sale nada; lo que sale es la lista menos lo quitado; nada excluido sale; las
    propuestas no cambian el resultado hasta que la Comisión acepta; el escáner independiente da 0."""
    case = e2e
    assert client.login(username=case.user.username, password=TEST_PASSWORD)
    results_before = list(am.Result.objects.order_by("pk").values_list("pk", "outcome"))

    # 1. «Ver qué saldría»: encola la clasificación local; todavía nada sale.
    assert client.post(reverse("second_pass:preparar", args=[case.procedure.pk])).status_code == 302
    waiting = tm.Job.objects.get(kind="classify_documents")
    assert waiting.status == tm.JobStatus.QUEUED and external_count() == 0
    assert "Estamos revisando de qué trata cada archivo." in plain(section(client, case))
    done = jobs.run_next(kinds=(tm.JobKind.CLASSIFY_DOCUMENTS,))
    assert done.pk == waiting.pk
    done.refresh_from_db()
    assert done.status == tm.JobStatus.DONE, done.error

    # 2. La lista: lo que sale y lo que no, con su motivo; el evaluador no ve ni agrega los excluidos.
    html = section(client, case)
    text = plain(html)
    assert "Parece un documento tributario: no sale." in text
    assert "Parece un documento de identidad: no sale." in text
    assert "Hoja de compliance: nunca sale." in text
    assert "Informe técnico del área: nunca sale." in text
    assert "No pudimos decir con seguridad de qué trata: no sale." in text
    boxes = {int(i) for i in re.findall(r'name="sale" value="(\d+)"', html)}
    expected = {case.documents["economica.pdf"].pk, case.documents["tecnica.pdf"].pk,
                case.b.documents.get().pk}
    assert boxes == expected
    assert external_count() == 0

    # 3. Quitar la técnica (destildar y «Ver qué saldría»), después autorizar lo que quedó.
    seen = re.findall(r'name="visto" value="(\d+)"', html)
    tech = case.documents["tecnica.pdf"].pk
    keep = [i for i in seen if int(i) != tech]
    moved = client.post(reverse("second_pass:ver", args=[case.procedure.pk]), {"visto": seen, "sale": keep})
    html = section(client, case, "?" + moved["Location"].split("?", 1)[1].split("#")[0])
    assert "Lo quitó usted." in plain(html)
    form = {"huella": re.search(r'name="huella" value="([0-9a-f]{64})"', html).group(1),
            "visto": re.findall(r'name="visto" value="(\d+)"', html), "sale": keep}
    assert client.post(reverse("second_pass:autorizar", args=[case.procedure.pk]), form).status_code == 302
    authorization = sp.Authorization.objects.get()
    assert authorization.user == case.user and external_count() == 0
    listed = {(o["oferta"], i["documento"]) for o in authorization.plan["ofertas"] for i in o["salen"]}
    assert listed == {(case.a.pk, case.documents["economica.pdf"].pk), (case.b.pk, case.b.documents.get().pk)}
    points = [(o["oferta"], p["requisito"]) for o in authorization.plan["ofertas"] for p in o["puntos"]]
    assert len(points) == 5

    # 4. El servicio atiende el pedido: respuestas por punto.
    number = {(o["oferta"], i["documento"]): i["numero_en_pedido"]
              for o in authorization.plan["ofertas"] for i in o["salen"]}
    econ_n = number[(case.a.pk, case.documents["economica.pdf"].pk)]
    other_n = number[(case.b.pk, case.b.documents.get().pk)]
    f, fake = case.f, case.fake

    def answer(offer, requirement, text):
        fake.respond(text, custom_id=request.custom_id_of(authorization, offer, requirement))

    answer(case.a, f[0], reply("cumple", "Lo dice la propuesta económica.", citas=[(econ_n, ECON)]))
    answer(case.a, f[1], reply("no_aplica", "No rige para esta oferta."))
    answer(case.a, f[5], reply("cumple", "Dicen que sí.", citas=[(econ_n, "Una cita que no existe en ningún archivo enviado.")]))
    answer(case.b, f[0], reply("no_cumple", "No cotiza lo pedido.", citas=[(other_n, OTHER)]))
    answer(case.b, f[1], reply("no_determinado", "No consta."))
    job = jobs.run_next(kinds=(tm.JobKind.SECOND_PASS,))
    job.refresh_from_db()
    assert job.status == tm.JobStatus.DONE, job.error

    # 5. Lo que salió: cinco pedidos, todos con la autorización, con el texto de lo autorizado y de nada más.
    events = list(AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST))
    assert all(e.detail["autorizacion"] == authorization.pk for e in events)
    assert len([e for e in events if e.detail["resultado"] == "ok"]) == 5 and len(fake.messages) == 5
    for payload in fake.messages:
        sent = payload.system + "\n" + "\n".join(text for _, text in payload.messages)
        offer_a = TOKENS["econ"] in sent
        for name in ("tech", "tax", "ident", "sheet", "report", "ambiguous"):
            assert TOKENS[name] not in sent, name
        assert (TOKENS["other"] in sent) != offer_a  # el texto de cada pedido es de una sola oferta
    # Las propuestas existen y el resultado vigente es el mismo hasta que la Comisión acepta.
    assert sp.Proposal.objects.count() == 5
    assert list(am.Result.objects.order_by("pk").values_list("pk", "outcome")) == results_before
    assert am.Decision.objects.count() == 0

    # 6. Las propuestas, en el punto; aceptar una, rechazar otra.
    def punto(offer, requirement):
        return reverse("expedientes:s4_par", args=[case.procedure.pk, offer.pk, requirement.pk])

    accepted = sp.Proposal.objects.get(offer=case.a, requirement=f[0])
    rejected = sp.Proposal.objects.get(offer=case.b, requirement=f[0])
    shown = plain(block_of(client.get(punto(case.a, f[0])).content.decode()))
    assert "El modelo externo propone: Cumple." in shown and "Aceptar la propuesta" in shown
    shown = plain(block_of(client.get(punto(case.a, f[1])).content.decode()))
    assert "El modelo externo propone: No aplica." in shown and "Aceptar la propuesta" not in shown
    shown = plain(block_of(client.get(punto(case.a, f[5])).content.decode()))
    assert "probablemente cumple" in shown and "No dio una cita que se pueda comprobar" in shown and "Se descartó una cita" in shown
    assert "Aceptar la propuesta" not in shown
    client.post(reverse("second_pass:propuesta_aceptar", args=[accepted.pk]), {"desde": "par"})
    client.post(reverse("second_pass:propuesta_rechazar", args=[rejected.pk]),
                {"desde": "par", "note": "No coincide con el pliego."})
    base_a, base_b = accepted.base_result, rejected.base_result
    assert review.effective_outcome(base_a) == "cumple"
    assert review.effective_outcome(base_b) == am.Outcome.NO_DETERMINADO
    assert am.Decision.objects.count() == 1 and sp.Decision.objects.count() == 2
    assert [r.outcome for r in am.Result.objects.order_by("pk")] == [o for _, o in results_before]

    # 7. El escáner independiente de la puerta: 0 archivos que salieron y no debían.
    permissions_read = permissions.read_password
    permissions.read_password = lambda prompt: TEST_PASSWORD
    out = StringIO()
    try:
        call_command("medir_relectura", "--usuario", case.user.username,
                     "--procedimiento", case.procedure.number, stdout=out)
    finally:
        permissions.read_password = permissions_read
    output = out.getvalue()
    leaks = next(line for line in output.splitlines() if line.startswith("Archivos que salieron y no debían"))
    assert ": 0 (" in leaks and "Pedidos de la etapa con un problema propio: 0" in output
    assert not any(token in output for token in TOKENS.values())


def test_without_authorizing_nothing_goes_out_however_much_the_screen_is_used(e2e, client):
    """REQ-216: pedir la lista, mirarla, quitar y poner archivos y recargar no deja ningún pedido
    externo ni ninguna autorización."""
    case = e2e
    assert client.login(username=case.user.username, password=TEST_PASSWORD)
    client.post(reverse("second_pass:preparar", args=[case.procedure.pk]))
    jobs.run_next(kinds=(tm.JobKind.CLASSIFY_DOCUMENTS,))
    html = section(client, case)
    seen = re.findall(r'name="visto" value="(\d+)"', html)
    for keep in ([], seen, seen[:1]):
        client.post(reverse("second_pass:ver", args=[case.procedure.pk]), {"visto": seen, "sale": keep})
        section(client, case)
    assert external_count() == 0 and sp.Authorization.objects.count() == 0
    assert not case.fake.messages
    assert not tm.Job.objects.filter(kind="second_pass").exists()
