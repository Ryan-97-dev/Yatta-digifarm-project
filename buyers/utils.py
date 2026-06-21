import decimal
from datetime import date, timedelta

from django.db.models import Avg, Count
from django.utils import timezone

from reviews.models import Review


def cart_item_count(request):
    cart = request.session.get('cart', {})
    return sum(item.get('quantity', 0) for item in cart.values())


def cart_line_count(request):
    return len(request.session.get('cart', {}))


def get_cart_items(request):
    from django.shortcuts import get_object_or_404
    from products.models import Product

    cart = request.session.get('cart', {})
    items = []
    total = decimal.Decimal('0.00')
    for product_id, item_data in cart.items():
        product = get_object_or_404(Product, pk=product_id)
        qty = item_data['quantity']
        subtotal = decimal.Decimal(item_data['price']) * qty
        total += subtotal
        items.append({'product': product, 'quantity': qty, 'subtotal': subtotal})
    return items, total


def farmer_avg_rating(farmer):
    agg = Review.objects.filter(product__farmer=farmer).aggregate(avg=Avg('rating'), count=Count('id'))
    return round(agg['avg'] or 0, 1), agg['count'] or 0


def product_avg_rating(product):
    agg = product.reviews.aggregate(avg=Avg('rating'), count=Count('id'))
    return round(agg['avg'] or 0, 1), agg['count'] or 0


def freshness_label(product):
    if not product.harvest_date:
        return 'Fresh', 'bg-secondary'
    days = (date.today() - product.harvest_date).days
    if days <= 2:
        return 'Very Fresh', 'bg-success'
    if days <= 7:
        return 'Fresh', 'bg-primary'
    if days <= 14:
        return 'Good', 'bg-info text-dark'
    return 'Standard', 'bg-secondary'


def time_ago(dt):
    if not dt:
        return ''
    now = timezone.now()
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    diff = now - dt
    seconds = int(diff.total_seconds())
    if seconds < 60:
        return 'Just now'
    if seconds < 3600:
        return f'{seconds // 60}m ago'
    if seconds < 86400:
        return f'{seconds // 3600}h ago'
    return f'{seconds // 86400}d ago'
