from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tallerweb', '0010_vehicle_optional_data'),
    ]

    operations = [
        migrations.AddField(
            model_name='partcatalog',
            name='purchase_unit_price',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True,
                                      verbose_name='precio de compra'),
        ),
        migrations.AlterField(
            model_name='partcatalog',
            name='suggested_unit_price',
            field=models.DecimalField(decimal_places=2, max_digits=12, verbose_name='precio de venta'),
        ),
    ]
