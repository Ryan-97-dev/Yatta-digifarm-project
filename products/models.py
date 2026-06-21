from django.db import models
from django.conf import settings

class Product(models.Model):
    CATEGORY_CHOICES = (
        ('grocery', 'Grocery'),
        ('meat', 'Meat'),
        ('dairy', 'Dairy'),
    )

    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='products', limit_choices_to={'role': 'farmer'})
    name = models.CharField(max_length=255)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=50, help_text="e.g., kg, litre, piece")
    quantity_available = models.DecimalField(max_digits=10, decimal_places=2)
    harvest_date = models.DateField(blank=True, null=True)
    product_image = models.ImageField(upload_to='product_images/', blank=True, null=True)
    is_available = models.BooleanField(default=True)
    freshness = models.CharField(
        max_length=20,
        choices=(
            ('very_fresh', 'Very Fresh'),
            ('fresh', 'Fresh'),
            ('expires_soon', 'Expires Soon'),
            ('ready_to_harvest', 'Ready to Harvest'),
        ),
        default='fresh'
    )
    approval_status = models.CharField(
        max_length=20,
        choices=(
            ('approved', 'Approved'),
            ('pending', 'Pending'),
            ('removed', 'Removed'),
        ),
        default='pending'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.farmer.username}"

    @property
    def inventory_status(self):
        if not self.is_available or self.quantity_available <= 0:
            return 'Out of Stock'
        if self.quantity_available <= 5:
            return 'Low Stock'
        return 'In Stock'
