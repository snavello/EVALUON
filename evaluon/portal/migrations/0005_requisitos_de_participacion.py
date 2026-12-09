# T-462 (spec 032, REQ-233; ADR-0105): `requirements` en los datos del procedimiento del Portal,
# los requisitos de participación leídos de la página. `{}` significa «no se leyó». Valor por omisión:
# no se actualiza ninguna fila. Se puede deshacer.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('portal', '0004_origen_en_documento'),
    ]

    operations = [
        migrations.AddField(
            model_name='portalproceduredata',
            name='requirements',
            field=models.JSONField(default=dict, verbose_name='requisitos de participación'),
        ),
    ]
