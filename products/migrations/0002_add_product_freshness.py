from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='freshness',
            field=models.CharField(
                choices=[
                    ('very_fresh', 'Very Fresh'),
                    ('fresh', 'Fresh'),
                    ('expires_soon', 'Expires Soon'),
                    ('ready_to_harvest', 'Ready to Harvest'),
                ],
                default='fresh',
                max_length=20,
            ),
        ),
    ]
