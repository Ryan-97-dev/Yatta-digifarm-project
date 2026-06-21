from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0002_add_product_freshness'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='approval_status',
            field=models.CharField(
                choices=[
                    ('approved', 'Approved'),
                    ('pending', 'Pending'),
                    ('removed', 'Removed'),
                ],
                default='pending',
                max_length=20,
            ),
        ),
    ]
