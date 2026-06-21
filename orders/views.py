import decimal
import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from payments.models import Payment
from payments.utils import initiate_stk_push
from products.models import Product

from .audit import log_audit
from .constants import (
    ORDER_STATUS_CANCELLED,
    ORDER_STATUS_CONFIRMED,
    ORDER_STATUS_DELIVERED,
    ORDER_STATUS_DISPATCHED,
    ORDER_STATUS_PAYMENT_VERIFIED,
    ORDER_STATUS_PLACED,
    ORDER_STATUS_PREPARING,
    STATUS_CHOICES,
    can_transition,
)
from .forms import OrderForm
from .models import Order, OrderItem
from .services import (
    buyer_delivery_location,
    create_orders_from_cart,
    notify_user,
    require_buyer,
)


def _admin_required(user):
    return user.is_superuser or getattr(user, 'role', None) == 'admin'


@login_required
@require_buyer
def view_cart(request):
    cart = request.session.get('cart', {})
    cart_items = []
    total = decimal.Decimal('0.00')

    for product_id, item_data in cart.items():
        product = get_object_or_404(Product, pk=product_id)
        subtotal = decimal.Decimal(item_data['price']) * item_data['quantity']
        total += subtotal
        cart_items.append({
            'product': product,
            'quantity': item_data['quantity'],
            'subtotal': subtotal,
        })

    return render(request, 'orders/cart.html', {'cart_items': cart_items, 'total': total})


@login_required
@require_buyer
def add_to_cart(request, product_id):
    if request.method != 'POST':
        return redirect('product_list')

    product = get_object_or_404(Product, pk=product_id)
    quantity = int(request.POST.get('quantity', 1))
    cart = request.session.get('cart', {})
    current_qty = cart.get(str(product_id), {}).get('quantity', 0)

    if current_qty + quantity > product.quantity_available:
        messages.error(request, f"Cannot add more than {product.quantity_available} to cart.")
        return redirect('product_detail', pk=product_id)

    if str(product_id) in cart:
        cart[str(product_id)]['quantity'] += quantity
    else:
        cart[str(product_id)] = {'quantity': quantity, 'price': str(product.price)}

    request.session['cart'] = cart
    messages.success(request, f"{product.name} added to your cart.")
    return redirect('view_cart')


@login_required
@require_buyer
def remove_from_cart(request, product_id):
    cart = request.session.get('cart', {})
    if str(product_id) in cart:
        del cart[str(product_id)]
        request.session['cart'] = cart
        messages.success(request, "Item removed from cart.")
    return redirect('view_cart')


@login_required
@require_buyer
def checkout(request):
    cart = request.session.get('cart', {})
    if not cart:
        messages.error(request, "Your cart is empty.")
        return redirect('product_list')

    delivery_location = buyer_delivery_location(request.user)

    if request.method == 'POST':
        if not delivery_location:
            messages.error(request, "Please set your delivery location on your profile before checkout.")
            return redirect('profile_edit')

        phone_number = request.POST.get('phone_number', request.user.phone_number or '')
        special_instructions = request.POST.get('special_instructions', '').strip()

        try:
            orders_created = create_orders_from_cart(request.user, cart, special_instructions)
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect('checkout')

        if phone_number:
            request.user.phone_number = phone_number
            request.user.save(update_fields=['phone_number'])

        request.session['cart'] = {}
        first_order = orders_created[0]
        if len(orders_created) > 1:
            messages.info(
                request,
                f'{len(orders_created)} orders created (one per farmer). Complete payment for each order.',
            )
        return redirect('orders_payment', order_id=first_order.id)

    return render(request, 'orders/checkout.html', {
        'delivery_location': delivery_location,
        'phone_number': request.user.phone_number or '',
    })


@login_required
@require_buyer
def order_payment(request, order_id):
    order = get_object_or_404(Order, pk=order_id, buyer=request.user)
    if order.status != ORDER_STATUS_PLACED:
        messages.info(request, "This order cannot be paid for.")
        return redirect('orders_buyer_orders')

    phone = request.user.phone_number or ''
    payment = Payment.objects.filter(order=order).first()
    if payment:
        phone = payment.phone_number

    if request.method == 'POST':
        phone_number = request.POST.get('phone_number', phone)
        if not phone_number:
            messages.error(request, "Phone number is required.")
            return render(request, 'orders/payment.html', {'order': order, 'phone_number': phone})

        payment, _ = Payment.objects.get_or_create(
            order=order,
            defaults={
                'buyer': request.user,
                'amount': order.total_amount,
                'phone_number': phone_number,
                'status': 'pending',
            },
        )
        payment.phone_number = phone_number
        payment.save()

        response = initiate_stk_push(
            phone_number,
            order.total_amount,
            f'YDF-{order.id}',
            f'Pay Order {order.id}',
        )
        if response.get('ResponseCode') == '0':
            payment.merchant_request_id = response.get('MerchantRequestID')
            payment.checkout_request_id = response.get('CheckoutRequestID')
            payment.save()
            log_audit('payment_initiated', request.user, 'Payment', payment.pk)
            return render(request, 'orders/payment.html', {
                'order': order,
                'phone_number': phone_number,
                'payment_pending': True,
                'checkout_request_id': payment.checkout_request_id,
            })

        messages.error(request, response.get('errorMessage', 'Failed to initiate M-Pesa payment.'))

    return render(request, 'orders/payment.html', {'order': order, 'phone_number': phone})


@login_required
@require_buyer
def order_payment_status(request, order_id):
    order = get_object_or_404(Order, pk=order_id, buyer=request.user)
    payment = Payment.objects.filter(order=order).first()
    if not payment:
        return JsonResponse({'status': 'pending'})

    if payment.status == 'pending':
        from payments.services import sync_product_payment_from_mpesa
        payment = sync_product_payment_from_mpesa(payment)
        order.refresh_from_db()

    return JsonResponse({
        'status': payment.status,
        'order_status': order.status,
        'receipt_number': payment.mpesa_receipt_number,
        'result_desc': payment.result_desc,
    })


@login_required
def buyer_orders(request):
    if request.user.role != 'buyer':
        messages.error(request, 'This page is for buyers only.')
        return redirect('dashboard')

    orders = (
        Order.objects.filter(buyer=request.user)
        .select_related('farmer')
        .prefetch_related('items__product')
        .order_by('-created_at')
    )
    status_filter = request.GET.get('status', '')
    if status_filter:
        orders = orders.filter(status=status_filter)

    return render(request, 'orders/buyer_orders.html', {
        'orders': orders,
        'status_filter': status_filter,
        'status_choices': STATUS_CHOICES,
    })


@login_required
def farmer_orders(request):
    if request.user.role != 'farmer':
        messages.error(request, 'This page is for farmers only.')
        return redirect('dashboard')

    orders = (
        Order.objects.filter(farmer=request.user)
        .select_related('buyer')
        .prefetch_related('items__product')
        .order_by('-created_at')
    )
    status_filter = request.GET.get('status', '')
    if status_filter:
        orders = orders.filter(status=status_filter)

    return render(request, 'orders/farmer_orders.html', {
        'orders': orders,
        'status_filter': status_filter,
        'status_choices': STATUS_CHOICES,
    })


@login_required
def manage_orders(request):
    if not _admin_required(request.user):
        return redirect('dashboard')

    orders = (
        Order.objects.select_related('buyer', 'farmer')
        .prefetch_related('items__product')
        .order_by('-created_at')
    )
    return render(request, 'orders/manage_orders.html', {'orders': orders})


@login_required
def add_order(request):
    if not _admin_required(request.user):
        return redirect('dashboard')

    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            order = form.save()
            log_audit('order_created', request.user, 'Order', order.pk)
            messages.success(request, f"Order #{order.pk} created successfully.")
            return redirect('manage_orders')
    else:
        form = OrderForm()

    return render(request, 'orders/order_form.html', {'form': form, 'title': 'Add Order'})


@login_required
def edit_order(request, pk):
    if not _admin_required(request.user):
        return redirect('dashboard')

    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        form = OrderForm(request.POST, instance=order)
        if form.is_valid():
            order = form.save()
            log_audit('order_updated', request.user, 'Order', order.pk)
            messages.success(request, f"Order #{order.pk} updated successfully.")
            return redirect('manage_orders')
    else:
        form = OrderForm(instance=order)

    return render(request, 'orders/order_form.html', {'form': form, 'title': f'Edit Order #{order.pk}'})


@login_required
@require_http_methods(['GET', 'POST'])
def update_order_status(request, pk, status):
    if not _admin_required(request.user):
        return redirect('dashboard')

    order = get_object_or_404(Order, pk=pk)
    valid_statuses = {choice[0] for choice in STATUS_CHOICES}
    if status not in valid_statuses:
        return HttpResponseBadRequest('Invalid order status.')

    if not can_transition(order.status, status):
        return HttpResponseBadRequest(
            f'Cannot move order from {order.get_status_display()} to {dict(STATUS_CHOICES).get(status, status)}.'
        )

    previous = order.status
    order.status = status
    now = timezone.now()
    if status == ORDER_STATUS_CONFIRMED and not order.confirmed_at:
        order.confirmed_at = now
    elif status == ORDER_STATUS_PREPARING and not order.ready_at:
        order.ready_at = now
    elif status == ORDER_STATUS_DISPATCHED and not order.dispatched_at:
        order.dispatched_at = now
    elif status == ORDER_STATUS_DELIVERED and not order.delivered_at:
        order.delivered_at = now
    order.save()

    log_audit(f'order_status_{status}', request.user, 'Order', order.pk)
    _notify_status_change(order, previous, status)
    messages.success(request, f"Order #{order.pk} status updated to {order.get_status_display()}.")
    return redirect('manage_orders')


def _notify_status_change(order, previous_status, new_status):
    if new_status == ORDER_STATUS_PAYMENT_VERIFIED:
        notify_user(order.farmer, f'Payment verified for order {order.order_number}.', 'payment')
        notify_user(order.buyer, f'Payment verified for order {order.order_number}.', 'payment')
    elif new_status in (ORDER_STATUS_CONFIRMED, ORDER_STATUS_PREPARING, ORDER_STATUS_DISPATCHED):
        notify_user(
            order.buyer,
            f'Order {order.order_number} is now {order.get_status_display().lower()}.',
            'order',
        )
    elif new_status == ORDER_STATUS_DELIVERED:
        notify_user(order.buyer, f'Order {order.order_number} has been delivered.', 'order')
        notify_user(order.farmer, f'Order {order.order_number} marked as delivered.', 'order')


@login_required
def delete_order(request, pk):
    if not _admin_required(request.user):
        return redirect('dashboard')

    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        order_id = order.pk
        order.delete()
        log_audit('order_deleted', request.user, 'Order', order_id)
        messages.success(request, f"Order #{order_id} deleted successfully.")
        return redirect('manage_orders')
    return render(request, 'orders/order_confirm_delete.html', {'order': order})
