# T-479 (REQ-241; spec 033, ADR-0107): la etapa de la autorización. Una columna con valor por
# omisión sobre una tabla de solo inserción: ADD COLUMN ... DEFAULT no hace UPDATE y no dispara
# el disparador `second_pass_authorization_append_only`; las filas guardadas quedan «relectura».
# Se puede deshacer.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('second_pass', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='authorization',
            name='stage',
            field=models.CharField(choices=[('relectura', 'Relectura de los puntos'), ('verificador', 'Segunda lectura de los «Cumple»')], default='relectura', max_length=12, verbose_name='etapa'),
        ),
        migrations.AddConstraint(
            model_name='authorization',
            constraint=models.CheckConstraint(condition=models.Q(('stage__in', ['relectura', 'verificador'])), name='second_pass_authorization_stage_valid'),
        ),
    ]
