from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from django.db.models import Sum, Count, Avg, Q
from django.utils import timezone
from datetime import timedelta
import csv
import json

from .forms import CustomUserCreationForm, CustomUserForm, ProfileForm, FarmerProfileForm, PlatformSettingsForm, PublicUserCreationForm
from .models import FarmerProfile, PlatformSettings, User

from advisories.models import SpecialistProfile


def register(request):
    if request.method == 'POST':
        form = PublicUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.account_status = 'pending'
            user.is_active = False
            user.save()
            messages.success(request, 'Registration submitted. Your account will be reviewed by the administrator.')
            return redirect('login')
    else:
        form = PublicUserCreationForm()
    return render(request, 'users/register.html', {'form': form})


def home(request):
    from products.models import Product
    from reviews.models import Review

    products = Product.objects.filter(is_available=True).select_related('farmer').order_by('-created_at')
    featured_products = list(products[:12])

    products_count = products.count()
    farmers_count = User.objects.filter(role='farmer').count()
    specialists_count = SpecialistProfile.objects.count()

    platform_reviews = (
        Review.objects.filter(comment__isnull=False)
        .exclude(comment='')
        .select_related('reviewer', 'product', 'specialist', 'specialist__user')
        .order_by('-created_at')[:24]
    )

    return render(request, 'landing.html', {
        'featured_products': featured_products,
        'products_count': products_count,
        'farmers_count': farmers_count,
        'specialists_count': specialists_count,
        'platform_reviews': platform_reviews,
    })

@login_required
def manage_users(request):
    if not _admin_required(request):
        return redirect('dashboard')
    users = User.objects.order_by('-date_joined')
    return render(request, 'users/manage_users.html', {'users': users})

@login_required
def add_user(request):
    if not _admin_required(request):
        return redirect('dashboard')
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            if user.account_status != 'approved':
                user.is_active = False
            user.save()
            messages.success(request, 'User created successfully.')
            return redirect('manage_users')
    else:
        form = CustomUserCreationForm()
    return render(request, 'users/user_form.html', {'form': form, 'title': 'Add User'})

@login_required
def edit_user(request, pk):
    if not _admin_required(request):
        return redirect('dashboard')
    user_obj = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        form = CustomUserForm(request.POST, request.FILES, instance=user_obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'User updated successfully.')
            return redirect('manage_users')
    else:
        form = CustomUserForm(instance=user_obj)
    return render(request, 'users/user_form.html', {'form': form, 'title': 'Edit User', 'user_obj': user_obj})

@login_required
def delete_user(request, pk):
    if not _admin_required(request):
        return redirect('dashboard')
    user_obj = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        user_obj.delete()
        messages.success(request, 'User deleted successfully.')
        return redirect('manage_users')
    return render(request, 'users/user_confirm_delete.html', {'user_obj': user_obj})

@login_required
def verify_specialist(request, pk):
    if not _admin_required(request):
        return redirect('dashboard')
    if request.method != 'POST':
        return redirect('manage_users')

    user_obj = get_object_or_404(User, pk=pk, role='specialist')
    try:
        specialist_profile = user_obj.specialist_profile
    except SpecialistProfile.DoesNotExist:
        messages.error(request, 'Specialist profile not found for this user.')
        return redirect('manage_users')

    specialist_profile.is_verified = True
    specialist_profile.save()
    messages.success(request, f"{user_obj.get_full_name() or user_obj.username} has been verified as a specialist.")
    return redirect('manage_users')

@login_required
def profile_edit(request):
    if request.user.role == 'buyer':
        return redirect('buyer_profile')

    profile = None
    if request.user.role == 'farmer':
        profile, _ = FarmerProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=request.user)
        farmer_form = FarmerProfileForm(request.POST, instance=profile) if request.user.role == 'farmer' else None
        if form.is_valid() and (farmer_form is None or farmer_form.is_valid()):
            form.save()
            if farmer_form:
                farmer_form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('dashboard')
    else:
        form = ProfileForm(instance=request.user)
        farmer_form = FarmerProfileForm(instance=profile) if request.user.role == 'farmer' else None

    return render(request, 'users/profile_edit.html', {
        'form': form,
        'farmer_form': farmer_form,
    })

@login_required
def _get_farmer_dashboard_context(request):
    from products.models import Product
    from orders.models import Order, OrderItem
    from advisories.models import Appointment
    from payments.commission import net_amount_for_order_item

    products = request.user.products.order_by('-created_at')
    order_items = OrderItem.objects.filter(product__farmer=request.user).select_related('order', 'product').order_by('-order__created_at')
    orders = Order.objects.filter(items__product__farmer=request.user).distinct().order_by('-created_at')
    earnings = sum(
        net_amount_for_order_item(item)
        for item in order_items
        if item.order.status in ['payment_verified', 'confirmed', 'preparing', 'dispatched', 'delivered']
    )
    total_stock = products.aggregate(total=Sum('quantity_available'))['total'] or 0
    product_breakdown = products.values('category').annotate(count=Count('pk'))
    low_stock = products.filter(quantity_available__lte=5, is_available=True)
    recent_orders = orders[:5]
    top_products = products.annotate(total_sold=Sum('orderitem__quantity'), revenue=Sum('orderitem__subtotal')).order_by('-revenue')[:4]
    upcoming_appointments = Appointment.objects.filter(farmer=request.user, appointment_date__gte=timezone.now().date()).order_by('appointment_date')[:5]
    order_status_counts = orders.values('status').annotate(count=Count('pk'))

    return {
        'products': products,
        'order_items': order_items,
        'orders': orders,
        'earnings': earnings,
        'pending_orders_count': orders.filter(status='placed').count(),
        'confirmed_orders_count': orders.filter(status='confirmed').count(),
        'ready_orders_count': orders.filter(status='preparing').count(),
        'delivered_orders_count': orders.filter(status='delivered').count(),
        'total_stock': total_stock,
        'product_breakdown': product_breakdown,
        'low_stock': low_stock,
        'recent_orders': recent_orders,
        'top_products': top_products,
        'upcoming_appointments': upcoming_appointments,
        'order_status_counts': {item['status']: item['count'] for item in order_status_counts},
    }

def _admin_required(request):
    """Check if user is admin (superuser or admin role)."""
    return request.user.is_superuser or request.user.role == 'admin'

@login_required
def dashboard(request):
    role = request.user.role
    is_admin_user = _admin_required(request)

    if is_admin_user:
        from products.models import Product
        from orders.models import Order
        from advisories.models import Appointment

        total_users = User.objects.count()
        total_buyers = User.objects.filter(role='buyer').count()
        total_farmers = User.objects.filter(role='farmer').count()
        total_specialists = User.objects.filter(role='specialist').count()
        total_products = Product.objects.count()
        total_orders = Order.objects.count()
        total_pending_orders = Order.objects.filter(status='placed').count()
        total_revenue = Order.objects.filter(status__in=['confirmed', 'preparing', 'dispatched', 'delivered']).aggregate(total=Sum('total_amount'))['total'] or 0
        try:
            from payments.commission import platform_commission_total
            total_platform_commission = platform_commission_total()
        except Exception:
            total_platform_commission = 0
        total_appointments = Appointment.objects.count()
        recent_users = User.objects.order_by('-date_joined')[:5]
        recent_orders = Order.objects.select_related('buyer').order_by('-created_at')[:5]
        recent_appointments = Appointment.objects.select_related('farmer', 'specialist__user').order_by('-created_at')[:5]
        pending_users = User.objects.filter(account_status='pending').order_by('-date_joined')[:5]
        recent_payments = []
        try:
            from payments.models import Payment
            recent_payments = Payment.objects.select_related('buyer', 'order').order_by('-initiated_at')[:5]
        except Exception:
            pass

        return render(request, 'users/dashboards/admin.html', {
            'total_users': total_users,
            'total_buyers': total_buyers,
            'total_farmers': total_farmers,
            'total_specialists': total_specialists,
            'total_products': total_products,
            'total_orders': total_orders,
            'total_pending_orders': total_pending_orders,
            'total_revenue': total_revenue,
            'total_platform_commission': total_platform_commission,
            'total_appointments': total_appointments,
            'recent_users': recent_users,
            'recent_orders': recent_orders,
            'recent_appointments': recent_appointments,
            'pending_users': pending_users,
            'recent_payments': recent_payments,
            'active_section': 'overview',
        })
    if role == 'farmer':
        context = _get_farmer_dashboard_context(request)
        context['active_section'] = 'overview'
        return render(request, 'users/dashboards/farmer.html', context)
    elif role == 'buyer':
        return redirect('buyer_overview')
    elif role == 'specialist':
        from advisories.models import SpecialistProfile, Appointment
        from payments.commission import recipient_net_earnings

        profile, created = SpecialistProfile.objects.get_or_create(user=request.user)
        appointments = Appointment.objects.filter(specialist=profile).order_by('-appointment_date')
        consultation_earnings = recipient_net_earnings(request.user, split_type='consultation_fee')
        last_30_days = timezone.now().date() - timedelta(days=30)
        recent_consultation_earnings = recipient_net_earnings(
            request.user,
            split_type='consultation_fee',
            since_date=last_30_days,
        )
        if consultation_earnings == 0:
            from payments.models import ConsultationPayment
            from payments.commission import calculate_split
            from users.models import PlatformSettings

            settings = PlatformSettings.load()
            successful_payments = ConsultationPayment.objects.filter(
                specialist=profile,
                status='successful',
            )
            consultation_earnings = sum(
                calculate_split(payment.amount, settings.consultation_commission_rate)[1]
                for payment in successful_payments
            )
            recent_consultation_earnings = sum(
                calculate_split(payment.amount, settings.consultation_commission_rate)[1]
                for payment in successful_payments.filter(confirmed_at__date__gte=last_30_days)
            )
        return render(request, 'users/dashboards/specialist.html', {
            'appointments': appointments,
            'profile': profile,
            'consultation_earnings': consultation_earnings,
            'recent_consultation_earnings': recent_consultation_earnings,
        })
    return redirect('home')

def _send_notification(user, message, ntype='general'):
    from notifications.models import Notification

    if ntype == 'order' and not user.notify_order_status:
        return
    if ntype == 'payment' and not user.notify_payment:
        return
    if ntype == 'general' and not user.notify_announcements:
        return

    Notification.objects.create(user=user, message=message, type=ntype)

@login_required
def admin_users(request):
    if not _admin_required(request):
        return redirect('dashboard')

    users_qs = User.objects.order_by('-date_joined')
    role = request.GET.get('role', '')
    status = request.GET.get('status', '')
    query = request.GET.get('q', '').strip()

    if role:
        users_qs = users_qs.filter(role=role)
    if status:
        users_qs = users_qs.filter(account_status=status)
    if query:
        users_qs = users_qs.filter(
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query) |
            Q(email__icontains=query) |
            Q(username__icontains=query)
        )

    export = request.GET.get('export', '')
    if export in ['csv', 'excel']:
        return _export_users_csv(users_qs)

    return render(request, 'users/dashboards/admin_users.html', {
        'users': users_qs,
        'selected_role': role,
        'selected_status': status,
        'search_query': query,
        'active_section': 'users'
    })

@login_required
def _export_users_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="yatta_digifarm-users.csv"'
    writer = csv.writer(response)
    writer.writerow(['Full Name', 'Email', 'Phone', 'Role', 'Account Status', 'Registered'])

    for user in queryset:
        writer.writerow([
            user.get_full_name() or user.username,
            user.email,
            user.phone_number or '',
            user.get_role_display(),
            user.get_account_status_display(),
            user.date_joined.strftime('%Y-%m-%d'),
        ])
    return response

@login_required
def admin_user_profile(request, pk):
    if not _admin_required(request):
        return redirect('dashboard')

    user_obj = get_object_or_404(User, pk=pk)
    farmer_profile = getattr(user_obj, 'farmer_profile', None)
    specialist_profile = getattr(user_obj, 'specialist_profile', None)
    products = user_obj.products.all() if user_obj.role == 'farmer' else None

    return render(request, 'users/dashboards/admin_user_profile.html', {
        'user_obj': user_obj,
        'farmer_profile': farmer_profile,
        'specialist_profile': specialist_profile,
        'products': products,
        'active_section': 'users'
    })

@login_required
def approve_user(request, pk):
    if not _admin_required(request) or request.method != 'POST':
        return redirect('dashboard')

    user_obj = get_object_or_404(User, pk=pk)
    user_obj.account_status = 'approved'
    user_obj.is_active = True
    user_obj.save()
    _send_notification(user_obj, 'Your account has been approved by the platform administrator.')
    messages.success(request, f'{user_obj.get_full_name() or user_obj.username} has been approved.')
    return redirect('admin_users')

@login_required
def reject_user(request, pk):
    if not _admin_required(request) or request.method != 'POST':
        return redirect('dashboard')

    user_obj = get_object_or_404(User, pk=pk)
    user_obj.account_status = 'rejected'
    user_obj.is_active = False
    user_obj.save()
    _send_notification(user_obj, 'Your account registration has been rejected. Please contact support for details.')
    messages.success(request, f'{user_obj.get_full_name() or user_obj.username} has been rejected.')
    return redirect('admin_users')

@login_required
def suspend_user(request, pk):
    if not _admin_required(request) or request.method != 'POST':
        return redirect('dashboard')

    user_obj = get_object_or_404(User, pk=pk)
    user_obj.account_status = 'suspended'
    user_obj.is_active = False
    user_obj.save()
    _send_notification(user_obj, 'Your account has been suspended. Please contact support for help.')
    messages.success(request, f'{user_obj.get_full_name() or user_obj.username} has been suspended.')
    return redirect('admin_users')

@login_required
def admin_products(request):
    if not _admin_required(request):
        return redirect('dashboard')

    from products.models import Product

    products_qs = Product.objects.select_related('farmer').order_by('-created_at')
    category = request.GET.get('category', '')
    status = request.GET.get('status', '')
    query = request.GET.get('q', '').strip()

    if category:
        products_qs = products_qs.filter(category=category)
    if status:
        products_qs = products_qs.filter(approval_status=status)
    if query:
        products_qs = products_qs.filter(
            Q(name__icontains=query) |
            Q(farmer__username__icontains=query)
        )

    export = request.GET.get('export', '')
    if export in ['csv', 'excel']:
        return _export_products_csv(products_qs)

    return render(request, 'users/dashboards/admin_products.html', {
        'products': products_qs,
        'categories': Product.CATEGORY_CHOICES,
        'selected_category': category,
        'selected_status': status,
        'search_query': query,
        'active_section': 'products'
    })

@login_required
def _export_products_csv(queryset):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="yatta_digifarm-products.csv"'
    writer = csv.writer(response)
    writer.writerow(['Product', 'Farmer', 'Category', 'Price', 'Stock', 'Listed', 'Status'])
    for product in queryset:
        writer.writerow([
            product.name,
            product.farmer.get_full_name() or product.farmer.username,
            product.get_category_display(),
            product.price,
            product.quantity_available,
            product.created_at.strftime('%Y-%m-%d'),
            product.get_approval_status_display(),
        ])
    return response

@login_required
def admin_product_detail(request, pk):
    if not _admin_required(request):
        return redirect('dashboard')

    from products.models import Product
    product = get_object_or_404(Product, pk=pk)
    return render(request, 'users/dashboards/admin_product_detail.html', {
        'product': product,
        'active_section': 'products'
    })

@login_required
def approve_product(request, pk):
    if not _admin_required(request) or request.method != 'POST':
        return redirect('dashboard')

    from products.models import Product
    product = get_object_or_404(Product, pk=pk)
    product.approval_status = 'approved'
    product.is_available = True
    product.save()
    _send_notification(product.farmer, f'Your product "{product.name}" has been approved and is now visible in the marketplace.', 'general')
    messages.success(request, f'{product.name} has been approved.')
    return redirect('admin_products')

@login_required
def remove_product(request, pk):
    if not _admin_required(request) or request.method != 'POST':
        return redirect('dashboard')

    from products.models import Product
    product = get_object_or_404(Product, pk=pk)
    product.approval_status = 'removed'
    product.is_available = False
    product.save()
    _send_notification(product.farmer, f'Your product "{product.name}" has been removed from the marketplace.', 'general')
    messages.success(request, f'{product.name} has been removed.')
    return redirect('admin_products')

@login_required
def admin_orders(request):
    if not _admin_required(request):
        return redirect('dashboard')

    from orders.models import Order

    orders_qs = Order.objects.select_related('buyer').order_by('-created_at')
    status = request.GET.get('status', '')
    query = request.GET.get('q', '').strip()
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')

    if status:
        orders_qs = orders_qs.filter(status=status)
    if query:
        orders_qs = orders_qs.filter(
            Q(order_number__icontains=query) |
            Q(buyer__username__icontains=query) |
            Q(items__product__farmer__username__icontains=query)
        ).distinct()
    if start_date:
        orders_qs = orders_qs.filter(created_at__date__gte=start_date)
    if end_date:
        orders_qs = orders_qs.filter(created_at__date__lte=end_date)

    total_orders = orders_qs.count()
    delivered_orders = orders_qs.filter(status='delivered').count()
    cancelled_orders = orders_qs.filter(status='cancelled').count()
    completion_rate = round((delivered_orders / total_orders) * 100, 1) if total_orders else 0

    return render(request, 'users/dashboards/admin_orders.html', {
        'orders': orders_qs,
        'selected_status': status,
        'search_query': query,
        'start_date': start_date,
        'end_date': end_date,
        'total_orders': total_orders,
        'delivered_orders': delivered_orders,
        'cancelled_orders': cancelled_orders,
        'completion_rate': completion_rate,
        'active_section': 'orders'
    })

@login_required
def admin_order_detail(request, pk):
    if not _admin_required(request):
        return redirect('dashboard')

    from orders.models import Order
    order = get_object_or_404(Order, pk=pk)
    return render(request, 'users/dashboards/admin_order_detail.html', {
        'order': order,
        'active_section': 'orders'
    })

@login_required
def mark_order_disputed(request, pk):
    if not _admin_required(request) or request.method != 'POST':
        return redirect('dashboard')

    from orders.models import Order
    order = get_object_or_404(Order, pk=pk)
    order.status = 'disputed'
    order.disputed_at = timezone.now()
    order.save()
    messages.success(request, f'Order {order.order_number} marked as disputed.')
    return redirect('admin_order_detail', pk=pk)

@login_required
def resolve_order_dispute(request, pk):
    if not _admin_required(request) or request.method != 'POST':
        return redirect('dashboard')

    from orders.models import Order
    order = get_object_or_404(Order, pk=pk)
    resolution_notes = request.POST.get('resolution_notes', '').strip()
    order.status = 'confirmed'
    order.resolved_at = timezone.now()
    order.dispute_notes = resolution_notes
    order.save()
    messages.success(request, f'Dispute for order {order.order_number} has been resolved.')
    return redirect('admin_order_detail', pk=pk)

@login_required
def admin_transactions(request):
    if not _admin_required(request):
        return redirect('dashboard')

    from payments.models import Payment
    from payments.commission import platform_commission_total

    transactions = Payment.objects.select_related('order', 'buyer').prefetch_related('commission_splits').order_by('-initiated_at')
    tx_type = request.GET.get('type', '')
    status = request.GET.get('status', '')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    query = request.GET.get('q', '').strip()

    if tx_type:
        transactions = transactions.filter(transaction_type=tx_type)
    if status:
        transactions = transactions.filter(status=status)
    if query:
        transactions = transactions.filter(
            Q(buyer__username__icontains=query) |
            Q(order__items__product__farmer__username__icontains=query)
        ).distinct()
    if start_date:
        transactions = transactions.filter(initiated_at__date__gte=start_date)
    if end_date:
        transactions = transactions.filter(initiated_at__date__lte=end_date)

    export = request.GET.get('export', '')
    if export in ['csv', 'excel']:
        return _export_transactions_csv(transactions)

    total_month = transactions.filter(initiated_at__month=timezone.now().month, initiated_at__year=timezone.now().year).aggregate(total=Sum('amount'))['total'] or 0
    total_overall = transactions.aggregate(total=Sum('amount'))['total'] or 0
    total_product = transactions.filter(transaction_type='product_sale').aggregate(total=Sum('amount'))['total'] or 0
    total_consultation = transactions.filter(transaction_type='consultation_fee').aggregate(total=Sum('amount'))['total'] or 0
    total_commission = platform_commission_total(split_type='product_sale')

    return render(request, 'users/dashboards/admin_transactions.html', {
        'transactions': transactions,
        'selected_type': tx_type,
        'selected_status': status,
        'search_query': query,
        'start_date': start_date,
        'end_date': end_date,
        'total_month': total_month,
        'total_overall': total_overall,
        'total_product': total_product,
        'total_consultation': total_consultation,
        'total_commission': total_commission,
        'active_section': 'transactions'
    })

@login_required
def _export_transactions_csv(queryset):
    from decimal import Decimal

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="yatta_digifarm-transactions.csv"'
    writer = csv.writer(response)
    writer.writerow(['Transaction ID', 'Buyer', 'Recipient', 'Type', 'Amount', 'Commission', 'Net Amount', 'Status', 'Created'])
    for tx in queryset.prefetch_related('commission_splits', 'order__items__product__farmer'):
        recipient = 'Multiple farmers'
        if tx.order.items.exists():
            farmer_names = list({item.product.farmer.get_full_name() or item.product.farmer.username for item in tx.order.items.all()})
            recipient = ', '.join(farmer_names[:2]) if len(farmer_names) > 2 else ', '.join(farmer_names)
        commission_total = sum((split.commission_amount for split in tx.commission_splits.all()), Decimal('0.00'))
        net_amount = Decimal(str(tx.amount)) - commission_total
        writer.writerow([
            tx.pk,
            tx.buyer.get_full_name() or tx.buyer.username,
            recipient,
            tx.get_transaction_type_display(),
            tx.amount,
            commission_total,
            net_amount,
            tx.get_status_display(),
            tx.initiated_at.strftime('%Y-%m-%d %H:%M'),
        ])
    return response

@login_required
def admin_transaction_detail(request, pk):
    if not _admin_required(request):
        return redirect('dashboard')

    from payments.models import Payment
    transaction = get_object_or_404(
        Payment.objects.prefetch_related('commission_splits__recipient', 'commission_splits__order_item__product'),
        pk=pk,
    )
    recipient = None
    if transaction.order.items.exists():
        farmers = list({item.product.farmer for item in transaction.order.items.all()})
        recipient = ', '.join([farmer.get_full_name() or farmer.username for farmer in farmers])

    commission_splits = transaction.commission_splits.all()
    total_commission = sum(split.commission_amount for split in commission_splits)
    total_net = sum(split.net_amount for split in commission_splits)

    return render(request, 'users/dashboards/admin_transaction_detail.html', {
        'transaction': transaction,
        'recipient': recipient,
        'commission_splits': commission_splits,
        'total_commission': total_commission,
        'total_net': total_net,
        'active_section': 'transactions'
    })

@login_required
def admin_reports(request):
    if not _admin_required(request):
        return redirect('dashboard')

    from django.db.models.functions import TruncDate
    from orders.models import Order, OrderItem
    from advisories.models import Appointment
    from payments.models import Payment

    range_filter = request.GET.get('range', 'month')
    now = timezone.now().date()
    if range_filter == 'week':
        start_date = now - timedelta(days=7)
    elif range_filter == 'year':
        start_date = now - timedelta(days=365)
    else:
        start_date = now - timedelta(days=30)

    sales = (
        Order.objects.filter(status__in=['confirmed', 'preparing', 'dispatched', 'delivered'], created_at__date__gte=start_date)
        .annotate(period=TruncDate('created_at'))
        .values('period')
        .annotate(total=Sum('total_amount'))
        .order_by('period')
    )
    sales_map = {item['period'].isoformat(): float(item['total'] or 0) for item in sales}
    period_dates = [start_date + timedelta(days=i) for i in range((now - start_date).days + 1)]
    sales_labels = [d.strftime('%b %d') for d in period_dates]
    sales_data = [sales_map.get(d.isoformat(), 0) for d in period_dates]

    popularity = (
        OrderItem.objects.filter(order__status__in=['confirmed', 'preparing', 'dispatched', 'delivered'])
        .values('product__name')
        .annotate(order_count=Count('pk'))
        .order_by('-order_count')[:10]
    )
    product_names = [item['product__name'] for item in popularity]
    product_counts = [item['order_count'] for item in popularity]

    top_farmers = (
        User.objects.filter(role='farmer')
        .annotate(total_sales=Sum('products__orderitem__subtotal'))
        .order_by('-total_sales')[:5]
    )
    top_buyers = (
        User.objects.filter(role='buyer')
        .annotate(order_count=Count('orders'))
        .order_by('-order_count')[:5]
    )

    category_revenue = (
        OrderItem.objects.filter(order__status__in=['confirmed', 'preparing', 'dispatched', 'delivered'])
        .values('product__category')
        .annotate(total=Sum('subtotal'))
    )
    category_labels = [item['product__category'].capitalize() for item in category_revenue]
    category_values = [float(item['total'] or 0) for item in category_revenue]

    user_growth_data = {}
    for role_name in ['farmer', 'buyer', 'specialist']:
        growth = (
            User.objects.filter(role=role_name, date_joined__date__gte=start_date)
            .annotate(period=TruncDate('date_joined'))
            .values('period')
            .annotate(count=Count('pk'))
            .order_by('period')
        )
        growth_map = {item['period'].isoformat(): item['count'] for item in growth}
        user_growth_data[role_name] = [growth_map.get(d.isoformat(), 0) for d in period_dates]

    appointments = Appointment.objects.filter(created_at__date__gte=start_date)
    total_consultations = appointments.count()
    total_completed = appointments.filter(status='completed').count()
    total_cancelled = appointments.filter(status='cancelled').count()
    most_booked_specialist = (
        Appointment.objects.values('specialist__user__username')
        .annotate(count=Count('pk'))
        .order_by('-count')
        .first()
    )
    most_booked_specialist_name = most_booked_specialist['specialist__user__username'] if most_booked_specialist else 'N/A'
    from payments.models import ConsultationPayment

    consultation_revenue = (
        ConsultationPayment.objects.filter(status='successful').aggregate(total=Sum('amount'))['total']
        or 0
    )
    from payments.commission import platform_commission_total

    product_commission = platform_commission_total(split_type='product_sale')
    consultation_commission = platform_commission_total(split_type='consultation_fee')
    total_platform_commission = product_commission + consultation_commission

    return render(request, 'users/dashboards/admin_reports.html', {
        'sales_labels': json.dumps(sales_labels),
        'sales_data': json.dumps(sales_data),
        'product_names': json.dumps(product_names),
        'product_counts': json.dumps(product_counts),
        'top_farmers': top_farmers,
        'top_buyers': top_buyers,
        'category_labels': json.dumps(category_labels),
        'category_values': json.dumps(category_values),
        'user_growth_labels': json.dumps(sales_labels),
        'user_growth_data': json.dumps(user_growth_data),
        'range_filter': range_filter,
        'total_consultations': total_consultations,
        'total_completed': total_completed,
        'total_cancelled': total_cancelled,
        'most_booked_specialist_name': most_booked_specialist_name,
        'consultation_revenue': consultation_revenue,
        'product_commission': product_commission,
        'consultation_commission': consultation_commission,
        'total_platform_commission': total_platform_commission,
        'active_section': 'reports'
    })

@login_required
def admin_settings(request):
    if not _admin_required(request):
        return redirect('dashboard')

    settings_obj = PlatformSettings.load()
    if request.method == 'POST':
        form = PlatformSettingsForm(request.POST, instance=settings_obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Platform settings updated successfully.')
            return redirect('admin_settings')
    else:
        form = PlatformSettingsForm(instance=settings_obj)

    return render(request, 'users/dashboards/admin_settings.html', {
        'form': form,
        'active_section': 'settings'
    })

@login_required
def admin_announcements(request):
    if not _admin_required(request):
        return redirect('dashboard')

    from notifications.models import Notification

    if request.method == 'POST':
        announcement = request.POST.get('announcement', '').strip()
        if announcement:
            users = User.objects.filter(is_active=True)
            notifications = [Notification(user=user, message=announcement, type='general') for user in users]
            Notification.objects.bulk_create(notifications)
            messages.success(request, 'Announcement sent to all active users.')
            return redirect('admin_announcements')
        messages.error(request, 'Please enter an announcement message.')

    announcements = Notification.objects.filter(type='general').order_by('-created_at')[:50]
    return render(request, 'users/dashboards/admin_announcements.html', {
        'announcements': announcements,
        'active_section': 'announcements'
    })

@login_required
def farmer_products(request):
    if request.user.role != 'farmer':
        return redirect('dashboard')
    from products.models import Product

    products = request.user.products.order_by('-created_at')
    category = request.GET.get('category', '')
    query = request.GET.get('q', '')
    if query:
        products = products.filter(name__icontains=query)
    if category:
        products = products.filter(category=category)

    return render(request, 'users/dashboards/farmer_products.html', {
        'products': products,
        'categories': Product.CATEGORY_CHOICES,
        'selected_category': category,
        'search_query': query,
        'active_section': 'products'
    })

@login_required
def farmer_orders(request):
    if request.user.role != 'farmer':
        return redirect('dashboard')
    from orders.models import Order

    orders = Order.objects.filter(farmer=request.user).select_related('buyer').order_by('-created_at')
    status = request.GET.get('status', '')
    search = request.GET.get('q', '')
    if status:
        orders = orders.filter(status=status)
    if search:
        search_filters = Q(buyer__username__icontains=search) | Q(buyer__delivery_address__icontains=search)
        if search.isdigit():
            search_filters |= Q(id=int(search))
        orders = orders.filter(search_filters)

    return render(request, 'users/dashboards/farmer_orders.html', {
        'orders': orders,
        'selected_status': status,
        'search_query': search,
        'active_section': 'orders'
    })

@login_required
def farmer_order_detail(request, pk):
    if request.user.role != 'farmer':
        return redirect('dashboard')
    from orders.models import Order
    from orders.constants import (
        ORDER_STATUS_CONFIRMED,
        ORDER_STATUS_DELIVERED,
        ORDER_STATUS_DISPATCHED,
        ORDER_STATUS_PAYMENT_VERIFIED,
        ORDER_STATUS_PREPARING,
        can_transition,
    )
    from orders.audit import log_audit
    from orders.services import notify_user

    order = get_object_or_404(Order, pk=pk, farmer=request.user)
    if request.method == 'POST':
        action = request.POST.get('action')
        transitions = {
            'approve': ORDER_STATUS_CONFIRMED,
            'mark_preparing': ORDER_STATUS_PREPARING,
            'mark_dispatched': ORDER_STATUS_DISPATCHED,
            'mark_delivered': ORDER_STATUS_DELIVERED,
        }
        if action in transitions:
            new_status = transitions[action]
            if not can_transition(order.status, new_status):
                messages.info(request, f'Cannot move order from {order.get_status_display()} to {dict(Order._meta.get_field("status").choices).get(new_status)}.')
            else:
                order.status = new_status
                now = timezone.now()
                if new_status == ORDER_STATUS_CONFIRMED and not order.confirmed_at:
                    order.confirmed_at = now
                elif new_status == ORDER_STATUS_PREPARING and not order.ready_at:
                    order.ready_at = now
                elif new_status == ORDER_STATUS_DISPATCHED and not order.dispatched_at:
                    order.dispatched_at = now
                elif new_status == ORDER_STATUS_DELIVERED and not order.delivered_at:
                    order.delivered_at = now
                order.save()
                log_audit(f'order_status_{new_status}', request.user, 'Order', order.pk)
                if new_status == ORDER_STATUS_CONFIRMED:
                    notify_user(order.buyer, f'Your order {order.order_number} has been confirmed by the farmer.', 'order')
                elif new_status in (ORDER_STATUS_PREPARING, ORDER_STATUS_DISPATCHED):
                    notify_user(order.buyer, f'Your order {order.order_number} is now {order.get_status_display().lower()}.', 'order')
                elif new_status == ORDER_STATUS_DELIVERED:
                    notify_user(order.buyer, f'Your order {order.order_number} has been delivered.', 'order')
                    notify_user(order.farmer, f'Order {order.order_number} marked as delivered.', 'order')
                messages.success(request, f'Order {order.order_number} updated to {order.get_status_display()}.')
            return redirect('farmer_order_detail', pk=order.pk)
    return render(request, 'users/dashboards/farmer_order_detail.html', {
        'order': order,
        'active_section': 'orders'
    })

@login_required
def farmer_earnings(request):
    if request.user.role != 'farmer':
        return redirect('dashboard')
    from products.models import Product
    from orders.models import OrderItem
    from payments.commission import net_amount_for_order_item, recipient_net_earnings
    from users.models import PlatformSettings

    products = request.user.products.order_by('-created_at')
    order_items = OrderItem.objects.filter(product__farmer=request.user).select_related('order')
    confirmed_earnings = recipient_net_earnings(request.user, split_type='product_sale')
    last_30_days = timezone.now().date() - timedelta(days=30)
    recent_earnings = recipient_net_earnings(
        request.user,
        split_type='product_sale',
        since_date=last_30_days,
    )
    if confirmed_earnings == 0:
        confirmed_earnings = sum(
            net_amount_for_order_item(item)
            for item in order_items
            if item.order.status in ['payment_verified', 'confirmed', 'preparing', 'dispatched', 'delivered']
        )
        recent_earnings = sum(
            net_amount_for_order_item(item)
            for item in order_items
            if item.order.status in ['payment_verified', 'confirmed', 'preparing', 'dispatched', 'delivered'] and item.order.created_at.date() >= last_30_days
        )
    settings = PlatformSettings.load()
    revenue_by_product = products.annotate(revenue=Sum('orderitem__subtotal')).order_by('-revenue')[:5]

    return render(request, 'users/dashboards/farmer_earnings.html', {
        'confirmed_earnings': confirmed_earnings,
        'recent_earnings': recent_earnings,
        'top_products': revenue_by_product,
        'commission_rate': settings.product_commission_rate,
        'active_section': 'earnings'
    })

@login_required
def farmer_appointments(request):
    if request.user.role != 'farmer':
        return redirect('dashboard')
    from advisories.models import Appointment, SpecialistProfile

    search = request.GET.get('q', '')
    specialty = request.GET.get('specialty', '')
    specialists = SpecialistProfile.objects.filter(is_verified=True).annotate(avg_rating=Avg('reviews__rating'))
    if search:
        specialists = specialists.filter(user__username__icontains=search)
    if specialty:
        specialists = specialists.filter(specialty=specialty)

    appointments = Appointment.objects.filter(farmer=request.user).order_by('-appointment_date')
    upcoming = appointments.filter(appointment_date__gte=timezone.now().date())

    return render(request, 'users/dashboards/farmer_appointments.html', {
        'appointments': appointments,
        'upcoming_appointments': upcoming,
        'specialists': specialists,
        'specialty_choices': SpecialistProfile.SPECIALTY_CHOICES,
        'selected_specialty': specialty,
        'search_query': search,
        'active_section': 'appointments'
    })

@login_required
def farmer_profile(request):
    if request.user.role != 'farmer':
        return redirect('dashboard')
    profile, _ = FarmerProfile.objects.get_or_create(user=request.user)
    return render(request, 'users/dashboards/farmer_profile.html', {
        'farmer_profile': profile,
        'active_section': 'profile'
    })
