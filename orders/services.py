import decimal
from collections import defaultdict

from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect

from notifications.models import Notification
from products.models import Product

from .audit import log_audit
from .constants import ORDER_STATUS_PLACED
from .models import Order, OrderItem


def notify_user(user, message, ntype='order'):
    if ntype == 'order' and not getattr(user, 'notify_order_status', True):
        return
    if ntype == 'payment' and not getattr(user, 'notify_payment', True):
        return
    Notification.objects.create(user=user, message=message, type=ntype)


def buyer_delivery_location(buyer):
    return (buyer.delivery_address or buyer.location or '').strip()


def group_cart_by_farmer(cart):
    """Group session cart entries by farmer user."""
    groups = defaultdict(list)
    for product_id, item_data in cart.items():
        product = Product.objects.select_related('farmer').get(pk=product_id)
        groups[product.farmer].append({
            'product': product,
            'quantity': item_data['quantity'],
            'unit_price': decimal.Decimal(item_data['price']),
        })
    return groups


def create_orders_from_cart(buyer, cart, special_instructions=''):
    """Create one order per farmer from the session cart. Returns list of Order instances."""
    if not buyer_delivery_location(buyer):
        raise ValueError('Buyer delivery location is required on profile before checkout.')

    orders_created = []
    for farmer, items in group_cart_by_farmer(cart).items():
        total = sum(item['unit_price'] * item['quantity'] for item in items)
        order = Order.objects.create(
            buyer=buyer,
            farmer=farmer,
            total_amount=total,
            special_instructions=special_instructions or '',
            status=ORDER_STATUS_PLACED,
        )
        for item in items:
            product = item['product']
            qty = item['quantity']
            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=qty,
                unit_price=item['unit_price'],
                subtotal=item['unit_price'] * qty,
            )
            product.quantity_available -= qty
            product.save(update_fields=['quantity_available'])

        log_audit('order_placed', buyer, 'Order', order.pk)
        notify_user(
            farmer,
            f'New order {order.order_number} placed for your product(s).',
            'order',
        )
        orders_created.append(order)

    notify_user(
        buyer,
        f'{len(orders_created)} order(s) placed. Complete M-Pesa payment to continue.',
        'order',
    )
    return orders_created


def require_buyer(view_func):
    """Redirect non-buyers away from buyer-only cart/checkout views."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if request.user.role != 'buyer':
            messages.error(request, 'Only buyers can use the cart.')
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper
