from django.db import models
from django.conf import settings
from products.models import Product

from .constants import ORDER_STATUS_PLACED, STATUS_CHOICES


class AuditLog(models.Model):
    action = models.CharField(max_length=100)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    model_name = models.CharField(max_length=100)
    record_id = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return f'{self.action} on {self.model_name}#{self.record_id}'


class Order(models.Model):
    DELIVERY_CONFIRMATION_CHOICES = (
        ('pending', 'Pending'),
        ('delivered', 'Delivered'),
        ('not_delivered', 'Not delivered'),
    )

    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='orders')
    farmer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='farmer_orders',
        limit_choices_to={'role': 'farmer'},
    )
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    special_instructions = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=ORDER_STATUS_PLACED)
    delivery_confirmation = models.CharField(
        max_length=20,
        choices=DELIVERY_CONFIRMATION_CHOICES,
        default='pending',
    )
    confirmed_at = models.DateTimeField(blank=True, null=True)
    ready_at = models.DateTimeField(blank=True, null=True)
    dispatched_at = models.DateTimeField(blank=True, null=True)
    delivered_at = models.DateTimeField(blank=True, null=True)
    disputed_at = models.DateTimeField(blank=True, null=True)
    resolved_at = models.DateTimeField(blank=True, null=True)
    dispute_notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Order #{self.pk} - {self.buyer.username}"

    @property
    def order_number(self):
        return f"YDF-{self.pk:05d}"

    @property
    def delivery_location(self):
        return (self.buyer.delivery_address or self.buyer.location or '').strip()


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.RESTRICT)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)

    def save(self, *args, **kwargs):
        self.subtotal = self.unit_price * self.quantity
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.quantity} x {self.product.name} (Order #{self.order.pk})"
