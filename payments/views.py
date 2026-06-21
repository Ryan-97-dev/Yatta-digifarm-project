from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
import json
import logging

from orders.models import Order
from advisories.models import Appointment
from .models import ConsultationPayment, Payment
from .commission import record_consultation_commission
from .services import (
    complete_product_payment,
    fail_product_payment,
    stk_result_is_pending,
    stk_result_is_success,
    sync_product_payment_from_mpesa,
)
from .utils import initiate_stk_push

logger = logging.getLogger(__name__)

@login_required
def initiate_payment(request, order_id):
    order = get_object_or_404(Order, pk=order_id, buyer=request.user)
    
    if order.status != ORDER_STATUS_PLACED:
        messages.info(request, "This order cannot be paid for.")
        return redirect('dashboard')

    initial_phone = ''
    existing_payment = Payment.objects.filter(order=order).first()
    if existing_payment:
        initial_phone = existing_payment.phone_number
    elif hasattr(request.user, 'phone_number') and request.user.phone_number:
        initial_phone = request.user.phone_number

    if request.method == 'POST':
        phone_number = request.POST.get('phone_number')
        if not phone_number:
            messages.error(request, "Phone number is required.")
            return render(request, 'payments/initiate_payment.html', {'order': order, 'phone_number': initial_phone})

        # Create or update Payment record
        payment, created = Payment.objects.get_or_create(
            order=order,
            defaults={
                'buyer': request.user,
                'amount': order.total_amount,
                'phone_number': phone_number,
                'status': 'pending'
            }
        )
        if not created:
            payment.phone_number = phone_number
            payment.save()

        # Call Daraja API
        reference = f"YDF-{order.id}"
        description = f"Pay Order {order.id}"
        response = initiate_stk_push(phone_number, order.total_amount, reference, description)

        if response.get('ResponseCode') == '0':
            payment.merchant_request_id = response.get('MerchantRequestID')
            payment.checkout_request_id = response.get('CheckoutRequestID')
            payment.save()
            return render(request, 'payments/initiate_payment.html', {
                'order': order,
                'phone_number': phone_number,
                'payment_pending': True,
                'checkout_request_id': payment.checkout_request_id,
                'merchant_request_id': payment.merchant_request_id,
            })
        else:
            # Extract error information
            error_msg = response.get('errorMessage', response.get('error', 'Unknown error'))
            response_code = response.get('ResponseCode', 'Unknown')
            
            # Provide more helpful error messages
            if '404' in str(error_msg) or '404' in str(response_code):
                user_message = "M-Pesa service temporarily unavailable. Please enable STK Push on your Daraja account."
            elif '401' in str(error_msg) or 'Unauthorized' in str(error_msg):
                user_message = "Payment configuration error. Please contact support."
            else:
                user_message = f"Failed to initiate payment: {error_msg}"
            
            logger.error(f"Payment initiation failed. Response: {response}")
            messages.error(request, user_message)
            return render(request, 'payments/initiate_payment.html', {'order': order, 'phone_number': phone_number})

    return render(request, 'payments/initiate_payment.html', {'order': order, 'phone_number': initial_phone})

@login_required
def payment_status(request, order_id):
    order = get_object_or_404(Order, pk=order_id, buyer=request.user)
    payment = getattr(order, 'payment', None)
    if not payment:
        return JsonResponse({'error': 'Payment not found'}, status=404)

    if payment.status == 'pending':
        payment = sync_product_payment_from_mpesa(payment)
        order.refresh_from_db()

    return JsonResponse({
        'status': payment.status,
        'order_status': order.status,
        'merchant_request_id': payment.merchant_request_id,
        'checkout_request_id': payment.checkout_request_id,
        'receipt_number': payment.mpesa_receipt_number,
        'result_desc': payment.result_desc,
        'amount': str(payment.amount),
        'confirmed_at': payment.confirmed_at.isoformat() if payment.confirmed_at else None,
    })


@login_required
def consultation_payment(request, appointment_id):
    appointment = get_object_or_404(
        Appointment.objects.select_related('farmer', 'specialist__user'),
        pk=appointment_id,
        farmer=request.user,
    )

    if appointment.status != 'completed':
        messages.info(request, 'Consultation payment is available after the specialist marks the service as completed.')
        return redirect('farmer_appointments')

    payment = ConsultationPayment.objects.filter(appointment=appointment).first()
    phone = request.user.phone_number or ''
    if payment:
        phone = payment.phone_number
        if payment.status == 'successful':
            return redirect('consultation_payment_success', appointment_id=appointment.pk)

    if request.method == 'POST':
        phone_number = request.POST.get('phone_number', phone)
        if not phone_number:
            messages.error(request, 'Phone number is required.')
            return render(request, 'payments/consultation_payment.html', {'appointment': appointment, 'phone_number': phone})

        payment, _ = ConsultationPayment.objects.get_or_create(
            appointment=appointment,
            defaults={
                'payer': request.user,
                'specialist': appointment.specialist,
                'amount': appointment.specialist.consultation_fee,
                'phone_number': phone_number,
                'status': 'pending',
            },
        )
        payment.payer = request.user
        payment.specialist = appointment.specialist
        payment.amount = appointment.specialist.consultation_fee
        payment.phone_number = phone_number
        payment.save()

        response = initiate_stk_push(
            phone_number,
            appointment.specialist.consultation_fee,
            f'CNSL-{appointment.id}',
            f'Consult {appointment.id}',
        )
        if response.get('ResponseCode') == '0':
            payment.merchant_request_id = response.get('MerchantRequestID')
            payment.checkout_request_id = response.get('CheckoutRequestID')
            payment.save()
            return render(request, 'payments/consultation_payment.html', {
                'appointment': appointment,
                'phone_number': phone_number,
                'payment_pending': True,
                'checkout_request_id': payment.checkout_request_id,
                'merchant_request_id': payment.merchant_request_id,
            })

        messages.error(request, response.get('errorMessage', 'Failed to initiate consultation payment.'))

    return render(request, 'payments/consultation_payment.html', {
        'appointment': appointment,
        'phone_number': phone,
    })


@login_required
def consultation_payment_status(request, appointment_id):
    appointment = get_object_or_404(Appointment, pk=appointment_id, farmer=request.user)
    payment = ConsultationPayment.objects.filter(appointment=appointment).first()
    if not payment:
        return JsonResponse({'status': 'pending'})
    return JsonResponse({
        'status': payment.status,
        'appointment_status': appointment.status,
        'merchant_request_id': payment.merchant_request_id,
        'checkout_request_id': payment.checkout_request_id,
        'receipt_number': payment.mpesa_receipt_number,
        'result_desc': payment.result_desc,
        'amount': str(payment.amount),
        'confirmed_at': payment.confirmed_at.isoformat() if payment.confirmed_at else None,
    })


@login_required
def consultation_payment_success(request, appointment_id):
    appointment = get_object_or_404(
        Appointment.objects.select_related('farmer', 'specialist__user').prefetch_related('messages'),
        pk=appointment_id,
        farmer=request.user,
    )
    payment = ConsultationPayment.objects.filter(appointment=appointment).first()
    return render(request, 'payments/consultation_payment_success.html', {
        'appointment': appointment,
        'payment': payment,
    })

@csrf_exempt
def mpesa_callback(request):
    """Handle M-Pesa STK push callback"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body.decode('utf-8'))
            logger.info(f"M-Pesa callback received: {data}")

            stk_callback = data.get('Body', {}).get('stkCallback', {})

            checkout_request_id = stk_callback.get('CheckoutRequestID')
            result_code = stk_callback.get('ResultCode')
            result_desc = stk_callback.get('ResultDesc')

            if not checkout_request_id:
                logger.warning("No CheckoutRequestID in callback")
                return JsonResponse({"ResultCode": 1, "ResultDesc": "Missing CheckoutRequestID"})

            try:
                payment = Payment.objects.get(checkout_request_id=checkout_request_id)
                payment.result_desc = result_desc
                payment.save(update_fields=['result_desc'])

                if stk_result_is_success(result_code):
                    callback_metadata = stk_callback.get('CallbackMetadata', {}).get('Item', [])
                    receipt_number = None

                    for item in callback_metadata:
                        if item.get('Name') == 'MpesaReceiptNumber':
                            receipt_number = item.get('Value')

                    complete_product_payment(payment, receipt_number=receipt_number, result_desc=result_desc)

                    buyer = payment.order.buyer
                    if getattr(buyer, 'notify_payment', True):
                        from notifications.models import Notification
                        Notification.objects.create(
                            user=buyer,
                            message=f"Payment received for order #{payment.order.id}. M-Pesa receipt: {receipt_number}.",
                            type='payment',
                        )

                    logger.info(f"Payment successful for order {payment.order.id}, receipt: {receipt_number}")

                elif stk_result_is_pending(result_code):
                    logger.info(f"Payment still pending for order {payment.order.id}: {result_desc}")
                else:
                    fail_product_payment(payment, result_desc=result_desc)
                    logger.warning(f"Payment failed for order {payment.order.id}: {result_desc}")

            except Payment.DoesNotExist:
                try:
                    payment = ConsultationPayment.objects.get(checkout_request_id=checkout_request_id)
                    payment.result_desc = result_desc
                    payment.save()

                    if stk_result_is_success(result_code):
                        callback_metadata = stk_callback.get('CallbackMetadata', {}).get('Item', [])
                        receipt_number = None

                        for item in callback_metadata:
                            if item.get('Name') == 'MpesaReceiptNumber':
                                receipt_number = item.get('Value')

                        payment.status = 'successful'
                        payment.mpesa_receipt_number = receipt_number
                        payment.confirmed_at = timezone.now()
                        payment.save()

                        record_consultation_commission(payment)

                        payer = payment.payer
                        specialist_user = payment.specialist.user
                        if getattr(payer, 'notify_payment', True):
                            from notifications.models import Notification
                            Notification.objects.create(
                                user=payer,
                                message=f"Consultation payment for appointment #{payment.appointment.id} was successful. Receipt: {receipt_number}.",
                                type='payment',
                            )
                        if getattr(specialist_user, 'notify_payment', True):
                            from notifications.models import Notification
                            Notification.objects.create(
                                user=specialist_user,
                                message=f"Consultation fee received for appointment #{payment.appointment.id}. Receipt: {receipt_number}.",
                                type='payment',
                            )

                        logger.info(f"Consultation payment successful for appointment {payment.appointment.id}, receipt: {receipt_number}")
                    else:
                        payment.status = 'failed'
                        payment.save()
                        logger.warning(f"Consultation payment failed for appointment {payment.appointment.id}: {result_desc}")

                except ConsultationPayment.DoesNotExist:
                    logger.error(f"Payment not found for CheckoutRequestID: {checkout_request_id}")
                    return JsonResponse({"ResultCode": 1, "ResultDesc": "Payment not found"})

            return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in callback: {e}")
            return JsonResponse({"ResultCode": 1, "ResultDesc": "Invalid JSON"})
        except Exception as e:
            logger.error(f"Callback processing error: {e}")
            return JsonResponse({"ResultCode": 1, "ResultDesc": str(e)})

    return JsonResponse({"ResultCode": 1, "ResultDesc": "Method not allowed"})

    return JsonResponse({"error": "Method not allowed"}, status=405)
