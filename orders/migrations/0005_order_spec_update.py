# Generated manually for order spec update

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def populate_farmer(apps, schema_editor):
    Order = apps.get_model('orders', 'Order')
    OrderItem = apps.get_model('orders', 'OrderItem')
    Product = apps.get_model('products', 'Product')
    User = apps.get_model('users', 'User')
    default_farmer = User.objects.filter(role='farmer').first()
    for order in Order.objects.all():
        item = OrderItem.objects.filter(order_id=order.pk).first()
        if item:
            product = Product.objects.get(pk=item.product_id)
            order.farmer_id = product.farmer_id
        elif default_farmer:
            order.farmer_id = default_farmer.pk
        if order.farmer_id:
            order.save(update_fields=['farmer_id'])


def migrate_statuses(apps, schema_editor):
    Order = apps.get_model('orders', 'Order')
    mapping = {'pending': 'placed', 'ready': 'preparing'}
    for order in Order.objects.all():
        if order.status in mapping:
            order.status = mapping[order.status]
            order.save(update_fields=['status'])


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('orders', '0004_order_delivery_confirmation'),
    ]

    operations = [
        migrations.CreateModel(
            name='AuditLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(max_length=100)),
                ('model_name', models.CharField(max_length=100)),
                ('record_id', models.PositiveIntegerField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='audit_logs', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ('-created_at',)},
        ),
        migrations.AddField(
            model_name='order',
            name='dispatched_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='order',
            name='farmer',
            field=models.ForeignKey(
                blank=True,
                null=True,
                limit_choices_to={'role': 'farmer'},
                on_delete=django.db.models.deletion.CASCADE,
                related_name='farmer_orders',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(populate_farmer, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='order',
            name='farmer',
            field=models.ForeignKey(
                limit_choices_to={'role': 'farmer'},
                on_delete=django.db.models.deletion.CASCADE,
                related_name='farmer_orders',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(migrate_statuses, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='order',
            name='status',
            field=models.CharField(
                choices=[
                    ('placed', 'Placed'),
                    ('payment_verified', 'Payment Verified'),
                    ('confirmed', 'Confirmed'),
                    ('preparing', 'Preparing'),
                    ('dispatched', 'Dispatched'),
                    ('delivered', 'Delivered'),
                    ('cancelled', 'Cancelled'),
                    ('disputed', 'Disputed'),
                ],
                default='placed',
                max_length=20,
            ),
        ),
        migrations.RemoveField(
            model_name='order',
            name='delivery_address',
        ),
    ]
