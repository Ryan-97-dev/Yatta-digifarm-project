from decimal import Decimal, ROUND_HALF_UP

from users.models import PlatformSettings

from orders.constants import is_revenue_status


def calculate_split(gross_amount, commission_rate_percent):
    """Return (commission_amount, net_amount) for a gross amount and rate (%)."""
    gross = Decimal(str(gross_amount))
    rate = Decimal(str(commission_rate_percent))
    commission = (gross * rate / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    net = (gross - commission).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return commission, net


def record_product_sale_commissions(payment):
    """Create per-order-item commission splits for a successful product payment."""
    from .models import CommissionSplit

    if payment.status != 'successful' or payment.commission_splits.exists():
        return

    settings = PlatformSettings.load()
    rate = settings.product_commission_rate

    for item in payment.order.items.select_related('product__farmer'):
        commission, net = calculate_split(item.subtotal, rate)
        CommissionSplit.objects.create(
            split_type='product_sale',
            payment=payment,
            order_item=item,
            recipient=item.product.farmer,
            gross_amount=item.subtotal,
            commission_rate=rate,
            commission_amount=commission,
            net_amount=net,
        )


def record_consultation_commission(consultation_payment):
    """Create a commission split for a successful consultation payment."""
    from .models import CommissionSplit

    if consultation_payment.status != 'successful' or consultation_payment.commission_splits.exists():
        return

    settings = PlatformSettings.load()
    rate = settings.consultation_commission_rate
    commission, net = calculate_split(consultation_payment.amount, rate)

    CommissionSplit.objects.create(
        split_type='consultation_fee',
        consultation_payment=consultation_payment,
        recipient=consultation_payment.specialist.user,
        gross_amount=consultation_payment.amount,
        commission_rate=rate,
        commission_amount=commission,
        net_amount=net,
    )


def net_amount_for_order_item(item):
    """Net farmer earnings for an order line, using stored split or a calculated fallback."""
    from .models import CommissionSplit

    split = CommissionSplit.objects.filter(order_item=item).first()
    if split:
        return split.net_amount

    if not is_revenue_status(item.order.status):
        return Decimal('0.00')

    payment = getattr(item.order, 'payment', None)
    if not payment or payment.status != 'successful':
        return Decimal('0.00')

    settings = PlatformSettings.load()
    _, net = calculate_split(item.subtotal, settings.product_commission_rate)
    return net


def recipient_net_earnings(recipient, split_type=None, since_date=None):
    """Sum net earnings for a farmer or specialist from recorded commission splits."""
    from django.db.models import Sum
    from .models import CommissionSplit

    qs = CommissionSplit.objects.filter(recipient=recipient)
    if split_type:
        qs = qs.filter(split_type=split_type)
    if since_date:
        qs = qs.filter(created_at__date__gte=since_date)
    return qs.aggregate(total=Sum('net_amount'))['total'] or Decimal('0.00')


def platform_commission_total(split_type=None, since_date=None):
    """Sum platform commission collected from successful payment splits."""
    from django.db.models import Sum
    from .models import CommissionSplit

    qs = CommissionSplit.objects.all()
    if split_type:
        qs = qs.filter(split_type=split_type)
    if since_date:
        qs = qs.filter(created_at__date__gte=since_date)
    return qs.aggregate(total=Sum('commission_amount'))['total'] or Decimal('0.00')
