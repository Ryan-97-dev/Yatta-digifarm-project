from django.contrib import admin
from .models import SpecialistProfile, AvailabilitySlot, Appointment, Message

@admin.register(SpecialistProfile)
class SpecialistProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'specialty', 'years_experience', 'consultation_fee', 'is_verified')
    list_filter = ('specialty', 'is_verified')

@admin.register(AvailabilitySlot)
class AvailabilitySlotAdmin(admin.ModelAdmin):
    list_display = ('specialist', 'day_of_week', 'start_time', 'end_time', 'is_booked')
    list_filter = ('day_of_week', 'is_booked')

@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('farmer', 'specialist', 'appointment_date', 'status')
    list_filter = ('status', 'appointment_date')

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'receiver', 'is_read', 'sent_at')
    list_filter = ('is_read', 'sent_at')
