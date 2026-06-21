from django.db import models
from django.conf import settings
from products.models import Product
from advisories.models import SpecialistProfile

class Review(models.Model):
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews', null=True, blank=True)
    specialist = models.ForeignKey(SpecialistProfile, on_delete=models.CASCADE, related_name='reviews', null=True, blank=True)
    order = models.OneToOneField(
        'orders.Order',
        on_delete=models.CASCADE,
        related_name='buyer_review',
        null=True,
        blank=True,
    )
    rating = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 6)])
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [['reviewer', 'product'], ['reviewer', 'specialist']]

    def __str__(self):
        target = self.product or self.specialist
        return f"{self.reviewer.username} → {target} ({self.rating}★)"
