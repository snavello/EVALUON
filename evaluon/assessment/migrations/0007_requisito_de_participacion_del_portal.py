# T-474 (spec 032, REQ-233): la clase de dato del Portal `requisito` (requisito de participación) en
# las citas. Solo agrega un valor permitido a la restricción `assessment_citation_portal_fields`: lo
# ya guardado no cambia y se puede deshacer.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('assessment', '0006_clase_del_requisito_y_pasadas'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='citation',
            name='assessment_citation_portal_fields',
        ),
        migrations.AlterField(
            model_name='citation',
            name='portal_kind',
            field=models.CharField(blank=True, choices=[('garantia', 'Garantía'), ('cotizacion', 'Cotización'), ('total', 'Total'), ('cuit', 'CUIT'), ('requisito', 'requisito de participación')], max_length=12, verbose_name='dato del Portal'),
        ),
        migrations.AddConstraint(
            model_name='citation',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('kind', 'portal'), _negated=True), models.Q(('kind', 'portal'), ('portal_item__isnull', False), ('document__isnull', True), ('reading__isnull', True), ('page__isnull', True), ('char_start__isnull', True), ('char_end__isnull', True), ('requirement_quote__isnull', True), ('norm_unit__isnull', True), ('answer__isnull', True), models.Q(('text', ''), _negated=True), ('portal_kind__in', ['garantia', 'cotizacion', 'total', 'cuit', 'requisito'])), _connector='OR'), name='assessment_citation_portal_fields'),
        ),
    ]
