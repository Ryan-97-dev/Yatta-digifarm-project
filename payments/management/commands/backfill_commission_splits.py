from django.core.management.base import BaseCommand

from payments.commission import record_consultation_commission, record_product_sale_commissions
from payments.models import ConsultationPayment, Payment


class Command(BaseCommand):
    help = 'Backfill commission splits for successful payments that do not have them yet.'

    def handle(self, *args, **options):
        product_count = 0
        consultation_count = 0

        for payment in Payment.objects.filter(status='successful').prefetch_related('commission_splits'):
            before = payment.commission_splits.count()
            record_product_sale_commissions(payment)
            after = payment.commission_splits.count()
            if after > before:
                product_count += 1

        for payment in ConsultationPayment.objects.filter(status='successful').prefetch_related('commission_splits'):
            before = payment.commission_splits.count()
            record_consultation_commission(payment)
            after = payment.commission_splits.count()
            if after > before:
                consultation_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Backfilled commission splits for {product_count} product payment(s) '
                f'and {consultation_count} consultation payment(s).'
            )
        )
