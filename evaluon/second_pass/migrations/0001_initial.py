# T-423 (REQ-216, REQ-218, REQ-221; plan 030, «Modelo de datos»): las cuatro tablas de la segunda
# pasada y su disparador de solo inserción (ver `second_pass/models.py`).

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

TABLES = (
    "second_pass_document_class",
    "second_pass_authorization",
    "second_pass_proposal",
    "second_pass_decision",
)

# Solo inserción (P6, P3): usa `assessment_reject_change`, de `assessment/0002_triggers`.
FORWARD = "".join(
    f"""
CREATE TRIGGER {table}_append_only
    BEFORE UPDATE OR DELETE ON {table}
    FOR EACH ROW EXECUTE FUNCTION assessment_reject_change();
"""
    for table in TABLES
)
REVERSE = "".join(f"DROP TRIGGER {table}_append_only ON {table};\n" for table in TABLES)


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('assessment', '0006_clase_del_requisito_y_pasadas'),
        ('audit', '0010_segunda_pasada'),
        ('offers', '0007_historial_y_alta_desde_los_archivos'),
        ('tenders', '0013_segunda_pasada'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Authorization',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('at', models.DateTimeField(default=django.utils.timezone.now, verbose_name='momento')),
                ('provider', models.CharField(max_length=40, verbose_name='servicio')),
                ('host', models.CharField(max_length=120, verbose_name='servidor')),
                ('model', models.CharField(max_length=120, verbose_name='modelo')),
                ('mode', models.CharField(choices=[('directo', 'Directo'), ('lotes', 'Por lotes')], max_length=10, verbose_name='modo')),
                ('parameters', models.JSONField(default=dict, verbose_name='parámetros')),
                ('estimate_usd', models.DecimalField(decimal_places=4, max_digits=10, verbose_name='estimado (USD)')),
                ('case_cap_usd', models.DecimalField(decimal_places=4, max_digits=10, verbose_name='tope del procedimiento (USD)')),
                ('spent_before_usd', models.DecimalField(decimal_places=4, max_digits=10, verbose_name='gastado antes (USD)')),
                ('list_sha256', models.CharField(max_length=64, verbose_name='huella de la lista')),
                ('plan', models.JSONField(verbose_name='lista autorizada')),
                ('event', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_authorizations', to='audit.auditevent', verbose_name='hecho registrado')),
                ('procedure', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_authorizations', to='tenders.procedure', verbose_name='procedimiento')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_authorizations', to=settings.AUTH_USER_MODEL, verbose_name='autorizó')),
            ],
            options={
                'verbose_name': 'autorización de una segunda lectura',
                'verbose_name_plural': 'autorizaciones de segunda lectura',
                'db_table': 'second_pass_authorization',
            },
        ),
        migrations.CreateModel(
            name='DocumentClass',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(choices=[('tributario', 'Tributario'), ('previsional', 'Previsional'), ('sanciones', 'De sanciones'), ('identidad', 'De identidad'), ('otro', 'Otro'), ('dudoso', 'Dudoso')], max_length=12, verbose_name='clase')),
                ('reason', models.CharField(choices=[('otro_confirmado', 'Otro, confirmado por la segunda lectura'), ('clase_excluida', 'De una clase que no sale'), ('control_dudoso', 'La lectura de control dejó la duda'), ('sin_respuesta', 'El motor local no respondió'), ('sin_lectura', 'Sin lectura del documento')], max_length=20, verbose_name='motivo')),
                ('windows', models.JSONField(default=list, verbose_name='ventanas')),
                ('instruction_version', models.CharField(max_length=60, verbose_name='versión de la instrucción')),
                ('instruction_sha256', models.CharField(max_length=64, verbose_name='huella de la instrucción')),
                ('model', models.CharField(max_length=120, verbose_name='modelo')),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now, verbose_name='clasificado')),
                ('document', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_classes', to='offers.document', verbose_name='documento')),
                ('reading', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_classes', to='offers.reading', verbose_name='lectura')),
            ],
            options={
                'verbose_name': 'clase de un documento',
                'verbose_name_plural': 'clases de los documentos',
                'db_table': 'second_pass_document_class',
            },
        ),
        migrations.CreateModel(
            name='Proposal',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('status', models.CharField(choices=[('propuesta', 'Propuesta'), ('sin_respuesta', 'Sin respuesta'), ('bloqueada', 'Bloqueada por la puerta'), ('tope', 'Detenida por el tope')], max_length=15, verbose_name='estado')),
                ('outcome_model', models.CharField(blank=True, choices=[('cumple', 'Cumple'), ('no_cumple', 'No cumple'), ('no_aplica', 'No aplica'), ('no_determinado', 'No determinado')], max_length=15, verbose_name='resultado según el modelo')),
                ('outcome', models.CharField(blank=True, choices=[('cumple', 'Cumple'), ('no_cumple', 'No cumple'), ('no_aplica', 'No aplica'), ('no_determinado', 'No determinado')], max_length=15, verbose_name='resultado mostrado')),
                ('rationale', models.TextField(blank=True, verbose_name='fundamento')),
                ('missing', models.TextField(blank=True, verbose_name='lo que falta')),
                ('citations', models.JSONField(default=list, verbose_name='citas ubicadas')),
                ('discarded', models.JSONField(default=list, verbose_name='citas descartadas')),
                ('cost_usd', models.DecimalField(decimal_places=6, default=0, max_digits=10, verbose_name='costo real (USD)')),
                ('model', models.CharField(blank=True, max_length=120, verbose_name='modelo que respondió')),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now, verbose_name='momento')),
                ('authorization', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='proposals', to='second_pass.authorization', verbose_name='autorización')),
                ('base_result', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_proposals', to='assessment.result', verbose_name='resultado vigente al pedir')),
                ('offer', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_proposals', to='offers.offer', verbose_name='oferta')),
                ('request_event', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_proposals', to='audit.auditevent', verbose_name='pedido registrado')),
                ('requirement', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_proposals', to='tenders.requirement', verbose_name='requisito')),
            ],
            options={
                'verbose_name': 'propuesta de segunda lectura',
                'verbose_name_plural': 'propuestas de segunda lectura',
                'db_table': 'second_pass_proposal',
            },
        ),
        migrations.CreateModel(
            name='Decision',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(choices=[('aceptar', 'Aceptar'), ('rechazar', 'Rechazar')], max_length=10, verbose_name='acción')),
                ('at', models.DateTimeField(default=django.utils.timezone.now, verbose_name='momento')),
                ('note', models.TextField(blank=True, verbose_name='nota')),
                ('decision', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_decisions', to='assessment.decision', verbose_name='corrección creada')),
                ('event', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_decisions', to='audit.auditevent', verbose_name='hecho registrado')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='second_pass_decisions', to=settings.AUTH_USER_MODEL, verbose_name='usuario')),
                ('proposal', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='decisions', to='second_pass.proposal', verbose_name='propuesta')),
            ],
            options={
                'verbose_name': 'decisión sobre una propuesta de segunda lectura',
                'verbose_name_plural': 'decisiones sobre propuestas de segunda lectura',
                'db_table': 'second_pass_decision',
            },
        ),
        migrations.AddConstraint(
            model_name='authorization',
            constraint=models.CheckConstraint(condition=models.Q(('mode__in', ['directo', 'lotes'])), name='second_pass_authorization_mode_valid'),
        ),
        migrations.AddConstraint(
            model_name='documentclass',
            constraint=models.CheckConstraint(condition=models.Q(('kind__in', ['tributario', 'previsional', 'sanciones', 'identidad', 'otro', 'dudoso'])), name='second_pass_document_class_kind_valid'),
        ),
        migrations.AddConstraint(
            model_name='documentclass',
            constraint=models.CheckConstraint(condition=models.Q(('reason__in', ['otro_confirmado', 'clase_excluida', 'control_dudoso', 'sin_respuesta', 'sin_lectura'])), name='second_pass_document_class_reason_valid'),
        ),
        migrations.AddConstraint(
            model_name='proposal',
            constraint=models.CheckConstraint(condition=models.Q(('status__in', ['propuesta', 'sin_respuesta', 'bloqueada', 'tope'])), name='second_pass_proposal_status_valid'),
        ),
        migrations.AddConstraint(
            model_name='proposal',
            constraint=models.CheckConstraint(condition=models.Q(('outcome_model__in', ['cumple', 'no_cumple', 'no_aplica', 'no_determinado']), ('outcome_model', ''), _connector='OR'), name='second_pass_proposal_outcome_model_valid'),
        ),
        migrations.AddConstraint(
            model_name='proposal',
            constraint=models.CheckConstraint(condition=models.Q(('outcome__in', ['cumple', 'no_cumple', 'no_aplica', 'no_determinado']), ('outcome', ''), _connector='OR'), name='second_pass_proposal_outcome_valid'),
        ),
        migrations.AddConstraint(
            model_name='proposal',
            constraint=models.UniqueConstraint(fields=('authorization', 'offer', 'requirement'), name='second_pass_proposal_point_unique'),
        ),
        migrations.AddConstraint(
            model_name='decision',
            constraint=models.CheckConstraint(condition=models.Q(('action__in', ['aceptar', 'rechazar'])), name='second_pass_decision_action_valid'),
        ),
        migrations.RunSQL(sql=FORWARD, reverse_sql=REVERSE),
    ]
