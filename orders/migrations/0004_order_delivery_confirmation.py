from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0003_order_dispute_notes_order_disputed_at_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='order',
            name='delivery_confirmation',
            field=models.CharField(
                choices=[('pending', 'Pending'), ('delivered', 'Delivered'), ('not_delivered', 'Not delivered')],
                default='pending',
                max_length=20,
            ),
        ),
    ]