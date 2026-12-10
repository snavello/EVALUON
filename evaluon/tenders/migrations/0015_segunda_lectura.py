# T-479 (REQ-242; spec 033, ADR-0107): el tipo de pedido `second_reading`, la segunda lectura
# de los «Cumple» que atiende solo `segunda_pasada_worker`. Se puede deshacer.

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tenders', '0014_articulos_citados'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='job',
            name='tenders_job_kind_valid',
        ),
        migrations.AlterField(
            model_name='job',
            name='kind',
            field=models.CharField(choices=[('read_document', 'Leer un documento'), ('propose_matrix', 'Proponer la matriz'), ('read_offer_document', 'Leer un documento de una oferta'), ('build_sheet', 'Armar la ficha de una oferta'), ('portal_explore', 'Explorar un proceso del Portal'), ('portal_review', 'Revisar un proceso del Portal'), ('evaluate_offers', 'Evaluar las ofertas'), ('propose_procedure', 'Proponer el procedimiento desde el pliego'), ('propose_offer', 'Proponer la oferta desde sus archivos'), ('classify_documents', 'Clasificar los documentos de las ofertas'), ('second_pass', 'Segunda lectura con un modelo externo'), ('second_reading', 'Segunda lectura de los «Cumple»')], max_length=20, verbose_name='tipo'),
        ),
        migrations.AddConstraint(
            model_name='job',
            constraint=models.CheckConstraint(condition=models.Q(('kind__in', ['read_document', 'propose_matrix', 'read_offer_document', 'build_sheet', 'portal_explore', 'portal_review', 'evaluate_offers', 'propose_procedure', 'propose_offer', 'classify_documents', 'second_pass', 'second_reading'])), name='tenders_job_kind_valid'),
        ),
    ]
