# T-462 (spec 032, REQ-238; ADR-0105): `norm_citations` en el requisito, los artículos que cita,
# reconocidos y buscados en la normativa. Valor por omisión (`[]`): no se actualiza ninguna fila y
# no se disparan los triggers de las versiones validadas (0002). Se puede deshacer.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tenders', '0013_segunda_pasada'),
    ]

    operations = [
        migrations.AddField(
            model_name='requirement',
            name='norm_citations',
            field=models.JSONField(default=list, verbose_name='artículos citados'),
        ),
    ]
