import logging

from django.utils import timezone

from orders.audit import log_audit
from orders.constants import ORDER_STATUS_PAYMENT_VERIFIED, ORDER_STATUS_PLACED
from orders.services import notify_user

from .commission import record_product_sale_commissions
from .utils import query_stk_push_status

logger = logging.getLogger(__name__)

PENDING_STK_RESULT_CODES = {'1037', '4999'}


def stk_result_is_success(result_code):
    return str(result_code) == '0'


def stk_result_is_pending(result_code):
    return str(result_code) in PENDING_STK_RESULT_CODES


def complete_product_payment(payment, receipt_number=None, result_desc=''):
    """Mark a product payment successful and advance the related order."""
    if payment.status == 'successful':
        return payment

    payment.status = 'successful'
    payment.mpesa_receipt_number = receipt_number or payment.mpesa_receipt_number
    payment.result_desc = result_desc or payment.result_desc
    payment.confirmed_at = timezone.now()
    payment.save()

    record_product_sale_commissions(payment)

    order = payment.order
    if order.status == ORDER_STATUS_PLACED:
        order.status = ORDER_STATUS_PAYMENT_VERIFIED
        order.save(update_fields=['status', 'updated_at'])
        log_audit('payment_verified', payment.buyer, 'Order', order.id)
        notify_user(
            order.farmer,
            f'Payment verified for order {order.order_number}.',
            'payment',
        )
        notify_user(
            payment.buyer,
            f'Payment verified for order {order.order_number}.',
            'payment',
        )

    logger.info('Payment %s completed for order %s', payment.pk, order.pk)
    return payment


def fail_product_payment(payment, result_desc=''):
    if payment.status == 'successful':
        return payment
    payment.status = 'failed'
    payment.result_desc = result_desc or payment.result_desc
    payment.save(update_fields=['status', 'result_desc'])
    return payment


def sync_product_payment_from_mpesa(payment):
    """
    Query Daraja for the STK result when the callback has not arrived yet.
    Returns the refreshed payment instance.
    """
    if payment.status != 'pending' or not payment.checkout_request_id:
        return payment

    response = query_stk_push_status(payment.checkout_request_id)
    if response.get('error'):
        logger.warning('STK query failed for payment %s: %s', payment.pk, response['error'])
        return payment

    response_code = response.get('ResponseCode')
    if response_code is not None and str(response_code) != '0':
        logger.info('STK query not ready for payment %s: %s', payment.pk, response)
        return payment

    result_code = response.get('ResultCode', response.get('ResponseCode'))
    result_desc = response.get('ResultDesc', response.get('ResponseDescription', ''))

    if stk_result_is_success(result_code):
        complete_product_payment(payment, result_desc=result_desc)
    elif stk_result_is_pending(result_code):
        payment.result_desc = result_desc
        payment.save(update_fields=['result_desc'])
    else:
        fail_product_payment(payment, result_desc=result_desc)

    payment.refresh_from_db()
    return payment
