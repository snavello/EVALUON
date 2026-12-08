# T-386 (spec 028, REQ-206; ADR-0088): la clase del requisito (`applicability`, con su restricción,
# y `depends_on`) y la pasada `clasificacion` en las restricciones de los pedidos de la propuesta y
# de las filas descartadas. Las columnas nuevas llevan valor por omisión («todos» y vacío): no se
# actualiza ninguna fila y no se disparan los triggers de las versiones validadas (0002). Se puede
# deshacer.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tenders', '0011_motivos_de_descarte_nuevos'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='discardedrow',
            name='tenders_discarded_row_source_pass_valid',
        ),
        migrations.RemoveConstraint(
            model_name='runstep',
            name='tenders_run_step_pass_name_valid',
        ),
        migrations.AddField(
            model_name='requirement',
            name='applicability',
            field=models.CharField(choices=[('todos', 'Obligatorio para todos'), ('condicional', 'Condicional'), ('posterior', 'Posterior a la adjudicación'), ('administracion', 'De la Administración')], default='todos', max_length=15, verbose_name='clase'),
        ),
        migrations.AddField(
            model_name='requirement',
            name='depends_on',
            field=models.TextField(blank=True, default='', verbose_name='depende de'),
        ),
        migrations.AlterField(
            model_name='runstep',
            name='pass_name',
            field=models.CharField(choices=[('extraccion', 'Extracción'), ('extraccion_2', 'Segunda extracción'), ('completitud', 'Completitud'), ('consecuencias', 'Consecuencias'), ('circulares', 'Circulares'), ('unificacion', 'Unificación de repetidas'), ('filtro', 'Filtro de sobrantes'), ('filtro_2', 'Filtro de sobrantes, segunda opinión'), ('respaldo_normativo', 'Respaldo normativo'), ('circulares_cambios', 'Extracción de cambios de circulares'), ('clasificacion', 'Clase del requisito')], max_length=20, verbose_name='pasada'),
        ),
        migrations.AddConstraint(
            model_name='discardedrow',
            constraint=models.CheckConstraint(condition=models.Q(('source_pass__in', ['extraccion', 'extraccion_2', 'completitud', 'consecuencias', 'circulares', 'unificacion', 'filtro', 'filtro_2', 'respaldo_normativo', 'circulares_cambios', 'clasificacion'])), name='tenders_discarded_row_source_pass_valid'),
        ),
        migrations.AddConstraint(
            model_name='requirement',
            constraint=models.CheckConstraint(condition=models.Q(('applicability__in', ['todos', 'condicional', 'posterior', 'administracion'])), name='tenders_requirement_applicability_valid'),
        ),
        migrations.AddConstraint(
            model_name='runstep',
            constraint=models.CheckConstraint(condition=models.Q(('pass_name__in', ['extraccion', 'extraccion_2', 'completitud', 'consecuencias', 'circulares', 'unificacion', 'filtro', 'filtro_2', 'respaldo_normativo', 'circulares_cambios', 'clasificacion'])), name='tenders_run_step_pass_name_valid'),
        ),
    ]
