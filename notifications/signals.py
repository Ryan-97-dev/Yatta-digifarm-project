from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from advisories.models import Appointment
from orders.constants import (
    ORDER_STATUS_CONFIRMED,
    ORDER_STATUS_DELIVERED,
    ORDER_STATUS_DISPATCHED,
    ORDER_STATUS_DISPUTED,
    ORDER_STATUS_PREPARING,
    ORDER_STATUS_CANCELLED,
)
from orders.models import Order

from .models import Notification


@receiver(pre_save, sender=Order)
def set_order_status_timestamps(sender, instance, **kwargs):
    if not instance.pk:
        return
    try:
        old = Order.objects.get(pk=instance.pk)
    except Order.DoesNotExist:
        return
    if old.status != instance.status:
        now = timezone.now()
        if instance.status == ORDER_STATUS_CONFIRMED and not instance.confirmed_at:
            instance.confirmed_at = now
        elif instance.status == ORDER_STATUS_PREPARING and not instance.ready_at:
            instance.ready_at = now
        elif instance.status == ORDER_STATUS_DISPATCHED and not instance.dispatched_at:
            instance.dispatched_at = now
        elif instance.status == ORDER_STATUS_DELIVERED and not instance.delivered_at:
            instance.delivered_at = now
        elif instance.status == ORDER_STATUS_DISPUTED and not instance.disputed_at:
            instance.disputed_at = now


@receiver(post_save, sender=Order)
def notify_on_order(sender, instance, created, **kwargs):
    if created:
        return
    if instance.status in [
        ORDER_STATUS_CONFIRMED,
        ORDER_STATUS_PREPARING,
        ORDER_STATUS_DISPATCHED,
        ORDER_STATUS_DELIVERED,
        ORDER_STATUS_CANCELLED,
        ORDER_STATUS_DISPUTED,
    ]:
        if getattr(instance.buyer, 'notify_order_status', True):
            Notification.objects.create(
                user=instance.buyer,
                message=f"Your order {instance.order_number} status changed to: {instance.get_status_display()}.",
                type='order',
            )


@receiver(post_save, sender=Appointment)
def notify_on_appointment(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            user=instance.specialist.user,
            message=f"New appointment request from {instance.farmer.username}: '{instance.topic}' on {instance.appointment_date}.",
            type='appointment',
        )
        Notification.objects.create(
            user=instance.farmer,
            message=f"Your appointment request with {instance.specialist.user.username} has been submitted and is pending confirmation.",
            type='appointment',
        )
    else:
        if instance.status in ['confirmed', 'cancelled', 'completed']:
            Notification.objects.create(
                user=instance.farmer,
                message=f"Your appointment with {instance.specialist.user.username} is now: {instance.get_status_display()}.",
                type='appointment',
            )
