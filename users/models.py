from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    ROLE_CHOICES = (
        ('farmer', 'Farmer'),
        ('buyer', 'Buyer'),
        ('specialist', 'Specialist'),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='buyer')
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    profile_photo = models.ImageField(upload_to='profile_photos/', blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, null=True)
    county = models.CharField(max_length=100, blank=True, null=True)
    delivery_address = models.TextField(blank=True, null=True)
    bio = models.TextField(blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    notify_order_status = models.BooleanField(default=True)
    notify_payment = models.BooleanField(default=True)
    notify_announcements = models.BooleanField(default=True)
    ACCOUNT_STATUS_CHOICES = (
        ('approved', 'Approved'),
        ('pending', 'Pending'),
        ('suspended', 'Suspended'),
        ('rejected', 'Rejected'),
    )
    account_status = models.CharField(max_length=20, choices=ACCOUNT_STATUS_CHOICES, default='pending')

    @property
    def display_role(self):
        if self.is_superuser:
            return 'Admin'
        return self.get_role_display()

    @property
    def has_specialist_profile(self):
        return self.role == 'specialist' and hasattr(self, 'specialist_profile')

    @property
    def is_specialist_verified(self):
        return self.has_specialist_profile and self.specialist_profile.is_verified

    def __str__(self):
        return f"{self.username} ({self.display_role})"

    @property
    def full_name(self):
        name = self.get_full_name().strip()
        return name or self.username


class FarmerProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='farmer_profile',
        limit_choices_to={'role': 'farmer'},
    )
    farm_name = models.CharField(max_length=255, blank=True)
    county = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return self.farm_name or self.user.username

class PlatformSettings(models.Model):
    product_commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=5.00)
    consultation_commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=10.00)
    require_farmer_id_verification = models.BooleanField(default=False)
    require_specialist_qualification = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Platform Setting'
        verbose_name_plural = 'Platform Settings'

    def __str__(self):
        return 'Platform settings'

    @classmethod
    def load(cls):
        return cls.objects.first() or cls.objects.create()
