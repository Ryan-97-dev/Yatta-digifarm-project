from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from orders.models import Order, OrderItem
from products.models import Product


User = get_user_model()


class BuyerOrderDetailDeliveryConfirmationTests(TestCase):
    def setUp(self):
        self.buyer = User.objects.create_user(username='buyer1', password='pass12345', role='buyer')
        self.farmer = User.objects.create_user(username='farmer1', password='pass12345', role='farmer')
        self.product = Product.objects.create(
            farmer=self.farmer,
            name='Tomatoes',
            category='grocery',
            description='Fresh tomatoes',
            price='100.00',
            unit='kg',
            quantity_available='10.00',
            is_available=True,
            approval_status='approved',
        )
        self.order = Order.objects.create(
            buyer=self.buyer,
            farmer=self.farmer,
            total_amount='100.00',
            status='delivered',
        )
        OrderItem.objects.create(
            order=self.order,
            product=self.product,
            quantity=1,
            unit_price='100.00',
        )

    def test_buyer_can_confirm_delivery(self):
        self.client.force_login(self.buyer)

        response = self.client.post(
            reverse('buyer_order_detail', args=[self.order.pk]),
            {'action': 'confirm_delivery'},
        )

        self.assertEqual(response.status_code, 302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.delivery_confirmation, 'delivered')
        self.assertEqual(self.order.status, 'delivered')

    def test_buyer_can_report_not_delivered(self):
        self.client.force_login(self.buyer)

        response = self.client.post(
            reverse('buyer_order_detail', args=[self.order.pk]),
            {'action': 'report_not_delivered'},
        )

        self.assertEqual(response.status_code, 302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.delivery_confirmation, 'not_delivered')
        self.assertEqual(self.order.status, 'disputed')