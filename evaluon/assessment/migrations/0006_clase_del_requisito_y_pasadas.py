# T-386 (spec 028, REQ-211, REQ-206; ADR-0092, ADR-0087, ADR-0089): el motivo «no se pudo evaluar»
# en un resultado y los propósitos `condicion`, `ausencia` y `rev_ausencia` en un paso. Solo agrega
# valores permitidos a dos restricciones: lo ya guardado no cambia y se puede deshacer.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('assessment', '0005_decisiones_de_descarte'),
        ('tenders', '0012_clase_del_requisito_y_pasadas'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='result',
            name='assessment_result_doubt_valid',
        ),
        migrations.RemoveConstraint(
            model_name='step',
            name='assessment_step_purpose_valid',
        ),
        migrations.AlterField(
            model_name='result',
            name='doubt',
            field=models.CharField(blank=True, choices=[('duda', 'Duda'), ('sin_corroborar', 'Sin corroborar'), ('contradiccion', 'Contradicción entre documentos'), ('lectura_incompleta', 'Lectura incompleta'), ('externo', 'Falta la hoja de compliance'), ('sin_cita', 'Sin cita ubicada'), ('sin_dato', 'Falta un dato'), ('pendiente_informe_tecnico', 'Pendiente del informe técnico'), ('no_se_pudo_leer', 'No se pudo leer'), ('en_portal', 'El documento está en el Portal'), ('falta_coincidencia', 'Falta de coincidencia con el Portal'), ('no_se_pudo_evaluar', 'No se pudo evaluar')], max_length=30, verbose_name='motivo de la duda'),
        ),
        migrations.AlterField(
            model_name='step',
            name='purpose',
            field=models.CharField(choices=[('grupo', 'Lectura de un grupo de documentos'), ('contraste', 'Contraste'), ('reescritura', 'Reescritura del requisito'), ('condicion', 'Verificación de una condición'), ('ausencia', 'Propuesta de ausencia'), ('rev_ausencia', 'Revisión de la ausencia')], max_length=15, verbose_name='para qué'),
        ),
        migrations.AddConstraint(
            model_name='result',
            constraint=models.CheckConstraint(condition=models.Q(('doubt__in', ['duda', 'sin_corroborar', 'contradiccion', 'lectura_incompleta', 'externo', 'sin_cita', 'sin_dato', 'pendiente_informe_tecnico', 'no_se_pudo_leer', 'en_portal', 'falta_coincidencia', 'no_se_pudo_evaluar']), ('doubt', ''), _connector='OR'), name='assessment_result_doubt_valid'),
        ),
        migrations.AddConstraint(
            model_name='step',
            constraint=models.CheckConstraint(condition=models.Q(('purpose__in', ['grupo', 'contraste', 'reescritura', 'condicion', 'ausencia', 'rev_ausencia'])), name='assessment_step_purpose_valid'),
        ),
    ]
