from django.contrib import admin
from .models import CommissionSplit, ConsultationPayment, Payment


@admin.register(CommissionSplit)
class CommissionSplitAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'split_type',
        'recipient',
        'gross_amount',
        'commission_rate',
        'commission_amount',
        'net_amount',
        'created_at',
    )
    list_filter = ('split_type', 'created_at')
    search_fields = ('recipient__username', 'payment__order__id', 'consultation_payment__appointment__id')
    ordering = ('-created_at',)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'buyer', 'order', 'transaction_type', 'amount', 'status', 'initiated_at')
    list_filter = ('status', 'transaction_type', 'initiated_at')
    search_fields = ('buyer__username', 'order__order_number', 'mpesa_receipt_number', 'merchant_request_id', 'checkout_request_id')
    ordering = ('-initiated_at',)


@admin.register(ConsultationPayment)
class ConsultationPaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'payer', 'specialist', 'appointment', 'amount', 'status', 'initiated_at')
    list_filter = ('status', 'initiated_at')
    search_fields = ('payer__username', 'specialist__user__username', 'appointment__topic', 'mpesa_receipt_number', 'merchant_request_id', 'checkout_request_id')
    ordering = ('-initiated_at',)
