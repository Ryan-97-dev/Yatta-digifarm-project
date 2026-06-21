import decimal
from io import BytesIO

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from notifications.models import Notification
from orders.constants import ORDER_STATUS_PLACED
from orders.models import Order
from orders.services import buyer_delivery_location, create_orders_from_cart
from payments.models import Payment
from products.models import Product
from reviews.models import Review
from users.models import FarmerProfile, User

from .constants import KENYA_COUNTIES
from .decorators import buyer_required
from .forms import (
    BuyerCheckoutForm,
    BuyerNotificationPrefsForm,
    BuyerPasswordChangeForm,
    BuyerProfileForm,
    BuyerReviewForm,
)
from .utils import (
    cart_item_count,
    farmer_avg_rating,
    freshness_label,
    get_cart_items,
    product_avg_rating,
    time_ago,
)


def _annotate_products(queryset):
    return queryset.select_related('farmer', 'farmer__farmer_profile').annotate(
        review_count=Count('reviews'),
        avg_rating=Avg('reviews__rating'),
        order_count=Count('orderitem'),
    )


def _notify(user, message, ntype='order'):
    if ntype == 'order' and not user.notify_order_status:
        return
    if ntype == 'payment' and not user.notify_payment:
        return
    if ntype == 'general' and not user.notify_announcements:
        return
    Notification.objects.create(user=user, message=message, type=ntype)


@login_required
@buyer_required
def buyer_overview(request):
    orders = request.user.orders.all()
    total_orders = orders.count()
    pending_orders = orders.filter(status=ORDER_STATUS_PLACED).count()
    ready_orders = orders.filter(status='preparing').count()
    delivered_orders = orders.filter(status='delivered').count()
    total_spent = (
        orders.filter(status__in=['payment_verified', 'confirmed', 'preparing', 'dispatched', 'delivered'])
        .aggregate(total=Sum('total_amount'))['total']
        or decimal.Decimal('0')
    )
    notifications = request.user.notifications.order_by('-created_at')[:5]
    recent_orders = (
        orders.prefetch_related('items__product__farmer')
        .order_by('-created_at')[:5]
    )
    recommended = _annotate_products(
        Product.objects.filter(is_available=True, approval_status__in=['approved', 'pending']).order_by('-created_at')[:6]
    )
    return render(request, 'buyers/overview.html', {
        'total_orders': total_orders,
        'pending_orders': pending_orders,
        'ready_orders': ready_orders,
        'delivered_orders': delivered_orders,
        'total_spent': total_spent,
        'notifications': notifications,
        'recent_orders': recent_orders,
        'recommended_products': recommended,
        'time_ago': time_ago,
    })


@login_required
@buyer_required
def buyer_browse_products(request):
    products = _annotate_products(Product.objects.filter(is_available=True, approval_status__in=['approved', 'pending']))
    query = request.GET.get('q', '').strip()
    category = request.GET.get('category', '')
    county = request.GET.get('county', '')
    min_price = request.GET.get('min_price', '')
    max_price = request.GET.get('max_price', '')
    sort = request.GET.get('sort', 'newest')

    if query:
        products = products.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category and category != 'all':
        products = products.filter(category=category)
    if county:
        products = products.filter(
            Q(farmer__county__iexact=county) | Q(farmer__farmer_profile__county__iexact=county)
        )
    if min_price:
        try:
            products = products.filter(price__gte=decimal.Decimal(min_price))
        except decimal.InvalidOperation:
            pass
    if max_price:
        try:
            products = products.filter(price__lte=decimal.Decimal(max_price))
        except decimal.InvalidOperation:
            pass

    if sort == 'price_asc':
        products = products.order_by('price')
    elif sort == 'price_desc':
        products = products.order_by('-price')
    elif sort == 'popular':
        products = products.order_by('-order_count', '-created_at')
    else:
        products = products.order_by('-created_at')

    product_cards = []
    for p in products:
        farmer = p.farmer
        fp = getattr(farmer, 'farmer_profile', None)
        frating, _ = farmer_avg_rating(farmer)
        fresh, fresh_class = freshness_label(p)
        product_cards.append({
            'product': p,
            'farmer_name': farmer.full_name,
            'county': (fp.county if fp and fp.county else farmer.county) or farmer.location or 'Kenya',
            'farmer_rating': frating,
            'freshness': fresh,
            'freshness_class': fresh_class,
            'avg_rating': round(p.avg_rating or 0, 1),
        })

    return render(request, 'buyers/browse_products.html', {
        'product_cards': product_cards,
        'query': query,
        'category': category,
        'county': county,
        'min_price': min_price,
        'max_price': max_price,
        'sort': sort,
        'counties': KENYA_COUNTIES,
        'categories': Product.CATEGORY_CHOICES,
    })


@login_required
@buyer_required
def buyer_product_detail(request, pk):
    product = get_object_or_404(_annotate_products(Product.objects.filter(pk=pk)))
    farmer = product.farmer
    fp, _ = FarmerProfile.objects.get_or_create(user=farmer)
    frating, fcount = farmer_avg_rating(farmer)
    prating, pcount = product_avg_rating(product)
    fresh, fresh_class = freshness_label(product)
    reviews = product.reviews.select_related('reviewer').order_by('-created_at')
    in_cart = str(product.pk) in request.session.get('cart', {})

    if request.method == 'POST':
        action = request.POST.get('action', 'cart')
        quantity = int(request.POST.get('quantity', 1))
        return _add_product_to_cart(request, product, quantity, redirect_buy_now=(action == 'buy_now'))

    return render(request, 'buyers/product_detail.html', {
        'product': product,
        'farmer_profile': fp,
        'farmer_rating': frating,
        'farmer_review_count': fcount,
        'product_rating': prating,
        'product_review_count': pcount,
        'freshness': fresh,
        'freshness_class': fresh_class,
        'reviews': reviews,
        'in_cart': in_cart,
    })


def _add_product_to_cart(request, product, quantity, redirect_buy_now=False):
    cart = request.session.get('cart', {})
    pid = str(product.pk)
    current = cart.get(pid, {}).get('quantity', 0)
    if current + quantity > product.quantity_available:
        messages.error(request, f'Only {product.quantity_available} {product.unit} available.')
        return redirect('buyer_product_detail', pk=product.pk)

    if pid in cart:
        cart[pid]['quantity'] += quantity
    else:
        cart[pid] = {'quantity': quantity, 'price': str(product.price)}
    request.session['cart'] = cart
    messages.success(request, f'{product.name} added to your cart.')

    if redirect_buy_now:
        return redirect('buyer_checkout')
    return redirect('buyer_cart')


@login_required
@buyer_required
def buyer_cart(request):
    cart_items, total = get_cart_items(request)
    if request.method == 'POST':
        action = request.POST.get('action')
        product_id = request.POST.get('product_id')
        if action == 'clear':
            request.session['cart'] = {}
            messages.success(request, 'Cart cleared.')
            return redirect('buyer_cart')
        if action == 'update' and product_id:
            qty = int(request.POST.get('quantity', 1))
            cart = request.session.get('cart', {})
            if str(product_id) in cart:
                if qty <= 0:
                    del cart[str(product_id)]
                else:
                    product = get_object_or_404(Product, pk=product_id)
                    if qty > product.quantity_available:
                        messages.error(request, f'Maximum available: {product.quantity_available}')
                        return redirect('buyer_cart')
                    cart[str(product_id)]['quantity'] = qty
                request.session['cart'] = cart
            return redirect('buyer_cart')
        if action == 'remove' and product_id:
            cart = request.session.get('cart', {})
            cart.pop(str(product_id), None)
            request.session['cart'] = cart
            messages.success(request, 'Item removed.')
            return redirect('buyer_cart')

    return render(request, 'buyers/cart.html', {
        'cart_items': cart_items,
        'total': total,
        'item_count': cart_item_count(request),
    })


@login_required
@buyer_required
def buyer_checkout(request):
    cart_items, total = get_cart_items(request)
    if not cart_items:
        messages.error(request, 'Your cart is empty.')
        return redirect('buyer_browse_products')

    initial = {
        'delivery_address': request.user.delivery_address or '',
        'phone_number': request.user.phone_number or '',
    }
    if request.method == 'POST':
        form = BuyerCheckoutForm(request.POST)
        if form.is_valid():
            cart = request.session.get('cart', {})
            if not cart:
                messages.error(request, 'Your cart is empty.')
                return redirect('buyer_browse_products')

            request.user.delivery_address = form.cleaned_data['delivery_address']
            request.user.phone_number = form.cleaned_data['phone_number']
            request.user.save(update_fields=['delivery_address', 'phone_number'])

            try:
                orders_created = create_orders_from_cart(
                    request.user,
                    cart,
                    form.cleaned_data.get('special_instructions') or '',
                )
            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect('buyer_checkout')

            request.session['cart'] = {}
            first_order = orders_created[0]
            if len(orders_created) > 1:
                messages.info(
                    request,
                    f'{len(orders_created)} orders created (one per farmer). Complete payment for each.',
                )
            return redirect('buyer_payment', order_id=first_order.pk)
    else:
        form = BuyerCheckoutForm(initial=initial)

    return render(request, 'buyers/checkout.html', {
        'form': form,
        'cart_items': cart_items,
        'total': total,
    })


@login_required
@buyer_required
def buyer_payment(request, order_id):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product'),
        pk=order_id,
        buyer=request.user,
    )
    if order.status != ORDER_STATUS_PLACED:
        messages.info(request, 'This order has already been processed.')
        return redirect('buyer_order_detail', pk=order.pk)

    phone = request.user.phone_number or ''
    payment = Payment.objects.filter(order=order).first()
    if payment:
        phone = payment.phone_number

    if request.method == 'POST':
        from payments.utils import initiate_stk_push

        phone_number = request.POST.get('phone_number', phone)
        if not phone_number:
            messages.error(request, 'Phone number is required.')
            return render(request, 'buyers/payment.html', {'order': order, 'phone_number': phone})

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
            phone_number, order.total_amount, f'YDF-{order.id}', f'Pay Order {order.id}'
        )
        if response.get('ResponseCode') == '0':
            payment.merchant_request_id = response.get('MerchantRequestID')
            payment.checkout_request_id = response.get('CheckoutRequestID')
            payment.save()
            return render(request, 'buyers/payment.html', {
                'order': order,
                'phone_number': phone_number,
                'payment_pending': True,
                'checkout_request_id': payment.checkout_request_id,
            })
        messages.error(request, response.get('errorMessage', 'Failed to initiate M-Pesa payment.'))

    return render(request, 'buyers/payment.html', {
        'order': order,
        'phone_number': phone,
    })


@login_required
@buyer_required
def buyer_payment_status(request, order_id):
    from django.http import JsonResponse

    order = get_object_or_404(Order, pk=order_id, buyer=request.user)
    try:
        payment = order.payment
    except Payment.DoesNotExist:
        payment = None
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
    })


@login_required
@buyer_required
def buyer_payment_success(request, order_id):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product__farmer'),
        pk=order_id,
        buyer=request.user,
    )
    try:
        payment = order.payment
    except Payment.DoesNotExist:
        payment = None
    return render(request, 'buyers/payment_success.html', {
        'order': order,
        'payment': payment,
    })


@login_required
@buyer_required
def buyer_payment_receipt(request, order_id):
    order = get_object_or_404(Order, pk=order_id, buyer=request.user)
    try:
        payment = order.payment
    except Payment.DoesNotExist:
        payment = None
    lines = [
        'YATTA DIGIFARM - Payment Receipt',
        f'Order: {order.order_number}',
        f'Date: {order.created_at.strftime("%d %b %Y %H:%M")}',
        f'Amount: KES {order.total_amount}',
        f'Status: {order.get_status_display()}',
    ]
    if payment and payment.mpesa_receipt_number:
        lines.append(f'M-Pesa Receipt: {payment.mpesa_receipt_number}')
    lines.append('')
    for item in order.items.all():
        lines.append(f'- {item.product.name} x{item.quantity} = KES {item.subtotal}')
    content = '\n'.join(lines)
    response = HttpResponse(content, content_type='text/plain')
    response['Content-Disposition'] = f'attachment; filename="receipt-{order.order_number}.txt"'
    return response


@login_required
@buyer_required
def buyer_orders(request):
    orders = request.user.orders.prefetch_related('items__product__farmer').order_by('-created_at')
    status_filter = request.GET.get('status', 'all')
    query = request.GET.get('q', '').strip()

    if status_filter and status_filter != 'all':
        orders = orders.filter(status=status_filter)
    if query:
        orders = orders.filter(
            Q(pk__icontains=query.replace('YDF-', '').replace('ydf-', ''))
            | Q(items__product__name__icontains=query)
            | Q(items__product__farmer__username__icontains=query)
        ).distinct()

    return render(request, 'buyers/orders.html', {
        'orders': orders,
        'status_filter': status_filter,
        'query': query,
    })


@login_required
@buyer_required
def buyer_order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product__farmer__farmer_profile'),
        pk=pk,
        buyer=request.user,
    )
    try:
        payment = order.payment
    except Payment.DoesNotExist:
        payment = None
    has_review = hasattr(order, 'buyer_review')
    farmer = order.farmer

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'cancel' and order.status == ORDER_STATUS_PLACED:
            for item in order.items.all():
                item.product.quantity_available += item.quantity
                item.product.save()
            order.status = 'cancelled'
            order.save()
            from orders.audit import log_audit
            log_audit('order_cancelled', request.user, 'Order', order.pk)
            messages.success(request, 'Order cancelled.')
            return redirect('buyer_order_detail', pk=pk)
        if action == 'confirm_delivery' and order.status == 'delivered':
            order.delivery_confirmation = 'delivered'
            order.save()
            messages.success(request, 'Thanks for confirming that the order was delivered.')
            return redirect('buyer_order_detail', pk=pk)
        if action == 'report_not_delivered' and order.status == 'delivered':
            order.delivery_confirmation = 'not_delivered'
            order.status = 'disputed'
            order.save()
            messages.warning(request, 'We marked this order as not delivered and sent it to dispute.')
            return redirect('buyer_order_detail', pk=pk)
        if action == 'reorder' and order.status == 'delivered':
            for item in order.items.all():
                if item.product.is_available:
                    _add_product_to_cart(request, item.product, item.quantity)
            return redirect('buyer_cart')

    return render(request, 'buyers/order_detail.html', {
        'order': order,
        'payment': payment,
        'has_review': has_review,
        'farmer': farmer,
    })


@login_required
@buyer_required
def buyer_reviews(request):
    reviews = (
        Review.objects.filter(reviewer=request.user, product__isnull=False)
        .select_related('product', 'product__farmer')
        .order_by('-created_at')
    )
    return render(request, 'buyers/reviews.html', {'reviews': reviews})


@login_required
@buyer_required
def buyer_review_submit(request, order_id):
    order = get_object_or_404(Order, pk=order_id, buyer=request.user, status='delivered')
    if hasattr(order, 'buyer_review'):
        messages.warning(request, 'You already reviewed this order.')
        return redirect('buyer_order_detail', pk=order.pk)

    item = order.items.first()
    if not item:
        messages.error(request, 'Order has no items.')
        return redirect('buyer_orders')

    product = item.product
    farmer = product.farmer

    if request.method == 'POST':
        form = BuyerReviewForm(request.POST)
        if form.is_valid():
            Review.objects.create(
                reviewer=request.user,
                product=product,
                order=order,
                rating=form.cleaned_data['rating'],
                comment=form.cleaned_data['comment'],
            )
            messages.success(request, 'Review submitted. Thank you!')
            return redirect('buyer_reviews')
    else:
        form = BuyerReviewForm()

    return render(request, 'buyers/review_form.html', {
        'form': form,
        'order': order,
        'product': product,
        'farmer': farmer,
        'title': 'Submit Review',
    })


@login_required
@buyer_required
def buyer_review_edit(request, pk):
    review = get_object_or_404(Review, pk=pk, reviewer=request.user)
    if request.method == 'POST':
        form = BuyerReviewForm(request.POST)
        if form.is_valid():
            review.rating = form.cleaned_data['rating']
            review.comment = form.cleaned_data['comment']
            review.save()
            messages.success(request, 'Review updated.')
            return redirect('buyer_reviews')
    else:
        form = BuyerReviewForm(initial={'rating': review.rating, 'comment': review.comment})

    return render(request, 'buyers/review_form.html', {
        'form': form,
        'review': review,
        'product': review.product,
        'farmer': review.product.farmer if review.product else None,
        'title': 'Edit Review',
    })


@login_required
@buyer_required
def buyer_review_delete(request, pk):
    review = get_object_or_404(Review, pk=pk, reviewer=request.user)
    if request.method == 'POST':
        review.delete()
        messages.success(request, 'Review deleted.')
        return redirect('buyer_reviews')
    return render(request, 'buyers/review_confirm_delete.html', {'review': review})


@login_required
@buyer_required
def buyer_notifications(request):
    notifications = request.user.notifications.order_by('-created_at')
    return render(request, 'buyers/notifications.html', {
        'notifications': notifications,
        'time_ago': time_ago,
    })


@login_required
@buyer_required
def buyer_notifications_mark_read(request):
    if request.method == 'POST':
        request.user.notifications.filter(is_read=False).update(is_read=True)
        messages.success(request, 'All notifications marked as read.')
    return redirect(request.POST.get('next', 'buyer_notifications'))


@login_required
@buyer_required
def buyer_profile(request):
    if request.method == 'POST':
        section = request.POST.get('section', 'profile')
        if section == 'profile':
            form = BuyerProfileForm(request.POST, request.FILES, instance=request.user)
            if form.is_valid():
                form.save()
                messages.success(request, 'Profile updated.')
                return redirect('buyer_profile')
        elif section == 'password':
            pwd_form = BuyerPasswordChangeForm(request.user, request.POST)
            if pwd_form.is_valid():
                user = pwd_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'Password updated.')
                return redirect('buyer_profile')
            form = BuyerProfileForm(instance=request.user)
            prefs_form = BuyerNotificationPrefsForm(instance=request.user)
            return render(request, 'buyers/profile.html', {
                'form': form,
                'pwd_form': pwd_form,
                'prefs_form': prefs_form,
                'counties': KENYA_COUNTIES,
            })
        elif section == 'prefs':
            prefs_form = BuyerNotificationPrefsForm(request.POST, instance=request.user)
            if prefs_form.is_valid():
                prefs_form.save()
                messages.success(request, 'Notification preferences saved.')
                return redirect('buyer_profile')

    form = BuyerProfileForm(instance=request.user)
    pwd_form = BuyerPasswordChangeForm(request.user)
    prefs_form = BuyerNotificationPrefsForm(instance=request.user)
    return render(request, 'buyers/profile.html', {
        'form': form,
        'pwd_form': pwd_form,
        'prefs_form': prefs_form,
        'counties': KENYA_COUNTIES,
    })


@login_required
@buyer_required
def buyer_add_to_cart(request, product_id):
    if request.method == 'POST':
        product = get_object_or_404(Product, pk=product_id, is_available=True)
        quantity = int(request.POST.get('quantity', 1))
        return _add_product_to_cart(request, product, quantity)
    return redirect('buyer_browse_products')
