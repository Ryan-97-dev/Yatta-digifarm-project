from django.db import models
from django.conf import settings
from orders.models import Order
from advisories.models import Appointment, SpecialistProfile

class Payment(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('successful', 'Successful'),
        ('failed', 'Failed'),
    )

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='payment')
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    TRANSACTION_TYPE_CHOICES = (
        ('product_sale', 'Product Sale'),
        ('consultation_fee', 'Consultation Fee'),
    )
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES, default='product_sale')
    mpesa_receipt_number = models.CharField(max_length=50, blank=True, null=True)
    merchant_request_id = models.CharField(max_length=100, blank=True, null=True)
    checkout_request_id = models.CharField(max_length=100, blank=True, null=True)
    phone_number = models.CharField(max_length=20)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    result_desc = models.CharField(max_length=255, blank=True, null=True)
    initiated_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"Payment for Order #{self.order.id} - {self.status}"

    @property
    def total_commission_amount(self):
        return sum(split.commission_amount for split in self.commission_splits.all())

    @property
    def total_net_amount(self):
        return sum(split.net_amount for split in self.commission_splits.all())


class CommissionSplit(models.Model):
    SPLIT_TYPE_CHOICES = (
        ('product_sale', 'Product Sale'),
        ('consultation_fee', 'Consultation Fee'),
    )

    split_type = models.CharField(max_length=20, choices=SPLIT_TYPE_CHOICES)
    payment = models.ForeignKey(
        'Payment',
        on_delete=models.CASCADE,
        related_name='commission_splits',
        blank=True,
        null=True,
    )
    consultation_payment = models.ForeignKey(
        'ConsultationPayment',
        on_delete=models.CASCADE,
        related_name='commission_splits',
        blank=True,
        null=True,
    )
    order_item = models.ForeignKey(
        'orders.OrderItem',
        on_delete=models.CASCADE,
        related_name='commission_splits',
        blank=True,
        null=True,
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='commission_splits',
    )
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2)
    commission_amount = models.DecimalField(max_digits=12, decimal_places=2)
    net_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return f"{self.get_split_type_display()} split — KES {self.net_amount} to {self.recipient.username}"


class ConsultationPayment(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('successful', 'Successful'),
        ('failed', 'Failed'),
    )

    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name='consultation_payment')
    payer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='consultation_payments')
    specialist = models.ForeignKey(SpecialistProfile, on_delete=models.CASCADE, related_name='consultation_payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    phone_number = models.CharField(max_length=20)
    mpesa_receipt_number = models.CharField(max_length=50, blank=True, null=True)
    merchant_request_id = models.CharField(max_length=100, blank=True, null=True)
    checkout_request_id = models.CharField(max_length=100, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    result_desc = models.CharField(max_length=255, blank=True, null=True)
    initiated_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"Consultation payment for Appointment #{self.appointment.id} - {self.status}"

    @property
    def total_commission_amount(self):
        return sum(split.commission_amount for split in self.commission_splits.all())

    @property
    def total_net_amount(self):
        return sum(split.net_amount for split in self.commission_splits.all())
