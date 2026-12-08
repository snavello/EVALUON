# T-423 (REQ-216, REQ-221; ADR-0099, ADR-0101): los tipos de pedido `classify_documents` y
# `second_pass`. Se puede deshacer.

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tenders', '0012_clase_del_requisito_y_pasadas'),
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
            field=models.CharField(choices=[('read_document', 'Leer un documento'), ('propose_matrix', 'Proponer la matriz'), ('read_offer_document', 'Leer un documento de una oferta'), ('build_sheet', 'Armar la ficha de una oferta'), ('portal_explore', 'Explorar un proceso del Portal'), ('portal_review', 'Revisar un proceso del Portal'), ('evaluate_offers', 'Evaluar las ofertas'), ('propose_procedure', 'Proponer el procedimiento desde el pliego'), ('propose_offer', 'Proponer la oferta desde sus archivos'), ('classify_documents', 'Clasificar los documentos de las ofertas'), ('second_pass', 'Segunda lectura con un modelo externo')], max_length=20, verbose_name='tipo'),
        ),
        migrations.AddConstraint(
            model_name='job',
            constraint=models.CheckConstraint(condition=models.Q(('kind__in', ['read_document', 'propose_matrix', 'read_offer_document', 'build_sheet', 'portal_explore', 'portal_review', 'evaluate_offers', 'propose_procedure', 'propose_offer', 'classify_documents', 'second_pass'])), name='tenders_job_kind_valid'),
        ),
    ]
