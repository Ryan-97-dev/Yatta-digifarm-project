from django import forms
from .models import Appointment, AvailabilitySlot, SpecialistProfile

class AppointmentBookingForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['slot', 'topic', 'description', 'appointment_date']
        widgets = {
            'appointment_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        specialist = kwargs.pop('specialist', None)
        super().__init__(*args, **kwargs)
        if specialist:
            self.fields['slot'].queryset = AvailabilitySlot.objects.filter(specialist=specialist, is_booked=False)

class SpecialistProfileForm(forms.ModelForm):
    class Meta:
        model = SpecialistProfile
        fields = ['specialty', 'years_experience', 'qualifications', 'consultation_fee']
        widgets = {
            'consultation_fee': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
        }

class AvailabilitySlotForm(forms.ModelForm):
    class Meta:
        model = AvailabilitySlot
        fields = ['day_of_week', 'start_time', 'end_time']
        widgets = {
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
        }
