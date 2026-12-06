"""Genera los documentos del caso inventado del corte vertical de la feature 028 (T-398; plan 028,
«Corte vertical»): un pliego y tres ofertas chicas. Todo el texto es inventado y público (P4): los
oferentes, los CUIT, los montos, el objeto y los números de proceso no son de ninguna contratación
real. Lo que se calca de los documentos reales es su forma: cláusulas numeradas en secciones,
una declaración jurada, una póliza de caución, un certificado, un detalle de precios por renglón y
una página escaneada.

Se corre dentro de la imagen de la aplicación (trae la fuente DejaVu y las bibliotecas):

    docker compose run --rm --no-deps app python tests/assessment/data/caso-028/generar.py

Escribe `pliego.pdf` y la carpeta `ofertas/` de esta carpeta (o de la que se pase como argumento). Si se vuelven a generar hay que
actualizar las huellas de `evaluacion-esperada.yaml` y la de `respuestas.yaml`. Reutiliza las
funciones de armado de escaneos del caso chico de la 008 (`tests/offers/data/caso-chico/generar.py`).
"""

import importlib.util
import random
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from tests.tenders.pdfs import para, table, tender_pdf  # noqa: E402

HERE = Path(__file__).resolve().parent
# Carpeta de salida: por omisión esta; un argumento la cambia (la copia de trabajo del contenedor puede
# estar montada de solo lectura).
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
SEED = 28
PROCEDURE = "CASO-028-INVENTADO"

_spec = importlib.util.spec_from_file_location(
    "caso_chico_008", ROOT / "tests" / "offers" / "data" / "caso-chico" / "generar.py")
_base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base)


def clause(text, width=88):
    """Las líneas de una cláusula (la numeración va en el texto): se corta a lo ancho de la página."""
    return textwrap.wrap(text, width=width)


PLIEGO = [
    [
        para("SECCIÓN I - BASES DE LA CONTRATACIÓN"),
        para("1. ALCANCE DEL SERVICIO",
             *clause("1.1. Se contrata el servicio de mantenimiento preventivo de los equipos de "
                     "climatización del edificio sintético del organismo.")),
        para("2. DOCUMENTACIÓN A PRESENTAR",
             *clause("2.1. Presentar, firmada por el "
                     "oferente, una declaración jurada de no tener impedimentos para contratar."),
             *clause("2.2. Si el oferente subcontrata parte de la prestación, deberá acompañar la "
                     "nómina de subcontratistas con la conformidad de cada uno."),
             *clause("2.3. Si el oferente es una micro, pequeña o mediana empresa, deberá "
                     "acompañar el certificado MiPyME vigente."),
             *clause("2.4. Acompañar la constancia de inscripción del oferente en el padrón de "
                     "proveedores del organismo."),
             *clause("2.5. Constituir domicilio en la ciudad de Villa Sintética e indicar una "
                     "dirección de correo electrónico para las notificaciones.")),
    ],
    [
        para("3. VERIFICACIONES DEL ORGANISMO",
             *clause("3.1. El organismo verificará durante la evaluación que el oferente no tenga "
                     "deudas exigibles con el organismo, consultando sus propios registros.")),
        para("SECCIÓN II - GARANTÍAS Y COTIZACIÓN"),
        para("4. GARANTÍAS",
             *clause("4.1. Constituir una garantía de oferta del cinco por ciento del monto "
                     "total cotizado."),
             *clause("4.2. El adjudicatario constituirá la garantía de ejecución del servicio dentro "
                     "de los siete días de recibida la orden de compra.")),
        para("5. COTIZACIÓN",
             *clause("5.1. Cotizar en pesos con impuestos incluidos, detallando el valor unitario "
                     "de los renglones."),
             *clause("5.2. Las ofertas no podrán incluir cláusulas de ajuste, actualización ni "
                     "redeterminación de precios.")),
        para("6. PLAZOS",
             *clause("6.1. El plazo máximo de entrega del primer servicio es de quince (15) días "
                     "corridos desde la recepción de la orden de compra.")),
    ],
]

# Renglón -> cantidad. Precios unitarios por oferente (los del cuadro del Portal, inventados).
CANTIDADES = {1: 12, 2: 4}
DESCRIPCIONES = {1: "Mantenimiento mensual de equipos split", 2: "Revisión trimestral de la sala"}
PRECIOS = {
    "a": {1: 20000, 2: 45000},
    "b": {1: 18000, 2: 46000},
    "c": {1: 19000, 2: 44500},
    "d": {1: 19500, 2: 44000},
}
NOMBRES = {"a": "Clima Sintético S.A.", "b": "Frío Sintético S.R.L.",
           "c": "Térmica Sintética S.A.", "d": "Aire Sintético S.A."}
CUIT = {"a": "30-00000001-0", "b": "30-00000002-0", "c": "30-00000004-0", "d": "30-00000005-0"}
POLIZA = {"a": 21000, "b": 12000, "c": 20300, "d": 20500}      # suma asegurada
PLAZO = {"a": (10, "diez"), "b": (20, "veinte"), "c": (15, "quince"), "d": (12, "doce")}


def money(value):
    return "$ " + f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def total(key):
    return sum(CANTIDADES[r] * PRECIOS[key][r] for r in CANTIDADES)


def header(key):
    return f"{NOMBRES[key].upper()} · Procedimiento {PROCEDURE}"


def precios(key):
    rows = [("Renglón", "Descripción", "Cantidad", "Precio unitario")]
    for number in CANTIDADES:
        rows.append((str(number), DESCRIPCIONES[number], str(CANTIDADES[number]),
                     money(PRECIOS[key][number])))
    return table(*rows)


def propuesta(key):
    name = NOMBRES[key]
    nota = para(
        "NOTA DE PRESENTACIÓN",
        *clause(f"Me dirijo a la Comisión Evaluadora para presentar la oferta de {name} en el "
                "procedimiento de referencia."),
        *clause("Constituimos domicilio en la ciudad de Villa Sintética, calle Inventada "
                f"{100 + ord(key)}, y denunciamos para las notificaciones la dirección "
                f"compras@{key}-sintetico.example."))
    declaracion = para(
        "DECLARACIÓN JURADA",
        *clause("Declaro bajo juramento que me encuentro habilitado para contratar con el "
                "organismo y que no estoy comprendido en ninguna causal de inhabilidad."))
    economica = [
        para("PROPUESTA ECONÓMICA", "Los precios se cotizan en pesos con impuestos incluidos."),
        precios(key),
        para(f"Total de la oferta: {money(total(key))}."),
    ]
    plazo = clause(f"Plazo de entrega: {PLAZO[key][0]} ({PLAZO[key][1]}) días corridos desde la "
                   "recepción de la orden de compra.")
    pago = "Forma de pago: a treinta días de la conformidad de la factura."
    if key == "a":
        prestacion = para(
            "CONDICIONES DE LA PRESTACIÓN",
            *clause("El servicio se prestará con personal propio del oferente, sin subcontratar "
                    "ninguna parte de la prestación."))
        comerciales = para("CONDICIONES COMERCIALES", pago, *plazo)
        return [[nota, declaracion, prestacion], economica + [comerciales]]
    if key == "b":
        prestacion = para(
            "CONDICIONES DE LA PRESTACIÓN",
            *clause("Para el mantenimiento de los equipos de la planta alta, el oferente "
                    "subcontratará a Mantenimiento Sintético Norte S.R.L., cuya nómina y "
                    "conformidad se acompañan."))
        comerciales = para(
            "CONDICIONES COMERCIALES", pago, *plazo,
            *clause("Los precios cotizados se actualizarán cada mes según la variación del "
                    "índice de precios mayoristas."))
        return [[nota, declaracion, prestacion], economica + [comerciales]]
    if key == "d":
        # La oferta D dice dos cosas sobre la subcontratación (aquí y en su declaración
        # complementaria) y su cláusula de revisión de precios no usa las palabras del pliego.
        prestacion = para(
            "CONDICIONES DE LA PRESTACIÓN",
            *clause("El oferente subcontratará a Mantenimiento Sintético Norte S.R.L. la revisión "
                    "de los equipos de la sala."))
        comerciales = para(
            "CONDICIONES COMERCIALES", pago, *plazo,
            *clause("Los importes cotizados quedan sujetos a revisión trimestral según el costo "
                    "de los insumos."))
        return [[nota, declaracion, prestacion], economica + [comerciales]]
    comerciales = para("CONDICIONES COMERCIALES", pago, *plazo)
    return [[nota, declaracion], economica + [comerciales]]


def poliza(key):
    name = NOMBRES[key]
    base = [
        para(f"SEGURO DE CAUCIÓN - PÓLIZA N° 000-000000{ord(key) - 96}",
             *clause(f"Aseguradora Sintética S.A. garantiza el cumplimiento de la obligación de "
                     f"{name} de mantener su oferta en el procedimiento {PROCEDURE}.")),
    ]
    prima = {"a": (840, 176.4), "b": (480, 96), "d": (820, 172.2)}[key]
    label = "Premio" if key == "b" else "Prima"
    tax = "Impuesto de sellos" if key == "b" else "Impuestos y sellos"
    base.append(para("CONDICIONES PARTICULARES",
                     f"{label}: {money(prima[0])}. {tax}: {money(prima[1])}.",
                     f"Suma asegurada: {money(POLIZA[key])}."))
    base.append(para("Esta póliza constituye la garantía de oferta."))
    return [base]


def poliza_paginas(key):
    """Las dos páginas de la póliza de C: la carátula, que se lee, y las condiciones particulares, con
    la suma asegurada, que se entregan escaneadas e ilegibles."""
    return [
        [para("SEGURO DE CAUCIÓN - PÓLIZA N° 000-0000003",
              *clause(f"Aseguradora Sintética S.A. garantiza el cumplimiento de la obligación de "
                      f"{NOMBRES[key]} de mantener su oferta en el procedimiento {PROCEDURE}."),
              "Las condiciones particulares figuran en la página siguiente.")],
        [para("CONDICIONES PARTICULARES",
              f"Prima: {money(812)}. Impuestos y sellos: {money(170.52)}.",
              f"Suma asegurada: {money(POLIZA[key])}.",
              "Esta póliza constituye la garantía de oferta.")],
    ]


def tachar(image, rng):
    """Un tachón y manchas que tapan por completo la zona del texto (la parte de arriba de la página):
    la página queda ilegible para una persona y para cualquier lector automático."""
    from PIL import ImageDraw
    width, height = image.size
    draw = ImageDraw.Draw(image)
    top, bottom = int(height * 0.08), int(height * 0.24)
    thick = int(height * 0.022)
    y = top
    while y < bottom:                       # tachones en zigzag de lado a lado
        points = [(int(width * 0.04), y)]
        for step in range(1, 9):
            points.append((int(width * (0.04 + 0.115 * step)),
                           y + (thick if step % 2 else -thick) + rng.randint(-8, 8)))
        draw.line(points, fill=25, width=thick)
        y += int(thick * 1.3)
    for _ in range(14):                     # manchas
        cx, cy = rng.randint(int(width * 0.05), int(width * 0.95)), rng.randint(top, bottom)
        r = rng.randint(int(thick * 0.8), int(thick * 2.2))
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rng.randint(10, 60))
    return image


def poliza_c():
    """El PDF de la póliza de C: la carátula (texto, «Página 1 de 2») y la página 2 escaneada."""
    import io

    import pypdfium2 as pdfium
    pages = poliza_paginas("c")
    rng = random.Random(SEED)
    scan = _base.render(pages)[1]
    scan = tachar(scan, rng)
    scan = _base.degrade(scan, rng, angle=-3.0, noise=110, blur=6.0, contrast=0.55)
    target = pdfium.PdfDocument(tender_pdf(pages, header=None))
    target.del_page(1)
    target.import_pages(pdfium.PdfDocument(_base.images_pdf([scan])))
    out = io.BytesIO()
    target.save(out)
    return out.getvalue()


def constancia(key):
    numero = {"a": "004512", "b": "004877", "c": "005031", "d": "005200"}[key]
    return [[
        para("CONSTANCIA DE INSCRIPCIÓN EN EL PADRÓN DE PROVEEDORES",
             *clause(f"Se deja constancia de que {NOMBRES[key]}, CUIT {CUIT[key]}, se encuentra "
                     f"inscripta en el padrón de proveedores con el número {numero} desde el "
                     "4 de febrero de 2025.")),
    ]]


def certificado_mipyme():
    """El certificado de B, como queda el texto de un escaneo: en mayúsculas, sin acentos y con un
    error de lectura («REV1STE»). El error está en la capa de texto para que el caso sea
    reproducible: no depende de un reconocimiento óptico."""
    return [[
        para("CERTIFICADO MIPYME",
             "SE CERTIFICA QUE FRIO SINTETICO S.R.L., CUIT 30-00000002-0, REV1STE EL CARACTER",
             "DE PEQUENA EMPRESA CON VIGENCIA HASTA EL 30 DE JUNIO DE 2027."),
    ]]


def nomina():
    return [[
        para("NÓMINA DE SUBCONTRATISTAS",
             *clause("Mantenimiento Sintético Norte S.R.L., CUIT 30-00000003-0: mantenimiento de "
                     "los equipos de la planta alta.")),
        para("CONFORMIDAD",
             *clause("Mantenimiento Sintético Norte S.R.L. presta su conformidad para ser "
                     "subcontratista de Frío Sintético S.R.L. en el procedimiento de referencia.")),
    ]]


def complementaria():
    """La declaración complementaria de D: dice lo contrario de lo que dice su oferta."""
    return [[
        para("DECLARACIÓN COMPLEMENTARIA",
             *clause("El oferente declara que prestará el servicio con su propio personal y que no "
                     "subcontratará ninguna parte de la prestación.")),
    ]]


def write(folder, name, data):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)


def main():
    write(OUT, "pliego.pdf", tender_pdf(PLIEGO, header=None))
    for key in ("a", "b", "c", "d"):
        folder = OUT / "ofertas" / f"oferente-{key}"
        head = header(key)
        write(folder, "oferta-propuesta.pdf", tender_pdf(propuesta(key), header=head))
        write(folder, "constancia-inscripcion.pdf", tender_pdf(constancia(key), header=head))
        if key == "c":
            write(folder, "poliza-caucion.pdf", poliza_c())
        else:
            write(folder, "poliza-caucion.pdf", tender_pdf(poliza(key), header=head))
        if key == "b":
            write(folder, "certificado-mipyme.pdf", tender_pdf(certificado_mipyme(), header=head))
            write(folder, "nomina-subcontratistas.pdf", tender_pdf(nomina(), header=head))
        if key == "d":
            write(folder, "declaracion-complementaria.pdf",
                  tender_pdf(complementaria(), header=head))


if __name__ == "__main__":
    main()
