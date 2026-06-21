from django.db import models
from django.conf import settings

class SpecialistProfile(models.Model):
    SPECIALTY_CHOICES = (
        ('crop', 'Crop / Plant'),
        ('livestock', 'Livestock'),
        ('dairy', 'Dairy'),
        ('general', 'General Agriculture'),
    )

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='specialist_profile', limit_choices_to={'role': 'specialist'})
    specialty = models.CharField(max_length=20, choices=SPECIALTY_CHOICES)
    years_experience = models.PositiveIntegerField(default=0)
    qualifications = models.TextField(blank=True, null=True)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    is_verified = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username} - {self.get_specialty_display()}"

class AvailabilitySlot(models.Model):
    DAY_CHOICES = (
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
        ('sunday', 'Sunday'),
    )

    specialist = models.ForeignKey(SpecialistProfile, on_delete=models.CASCADE, related_name='slots')
    day_of_week = models.CharField(max_length=10, choices=DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_booked = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.specialist.user.username} - {self.get_day_of_week_display()} {self.start_time.strftime('%H:%M')} to {self.end_time.strftime('%H:%M')}"

class Appointment(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    )

    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='appointments_as_farmer', limit_choices_to={'role': 'farmer'})
    specialist = models.ForeignKey(SpecialistProfile, on_delete=models.CASCADE, related_name='appointments')
    slot = models.ForeignKey(AvailabilitySlot, on_delete=models.SET_NULL, null=True, blank=True)
    topic = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    appointment_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Appt: {self.farmer.username} with {self.specialist.user.username} on {self.appointment_date}"

    @property
    def has_consultation_payment(self):
        return hasattr(self, 'consultation_payment')

class Message(models.Model):
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_messages')
    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name='messages', null=True, blank=True)
    content = models.TextField()
    is_read = models.BooleanField(default=False)
    sent_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"From {self.sender.username} to {self.receiver.username}"
