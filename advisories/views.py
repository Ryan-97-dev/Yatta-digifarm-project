from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from notifications.models import Notification
from .models import SpecialistProfile, Appointment, AvailabilitySlot
from .forms import AppointmentBookingForm, AvailabilitySlotForm, SpecialistProfileForm

def specialist_list(request):
    specialists = SpecialistProfile.objects.select_related('user').all()  # Show all specialists, not just verified ones
    specialty = request.GET.get('specialty', '')
    if specialty:
        specialists = specialists.filter(specialty=specialty)
    return render(request, 'advisories/specialist_list.html', {
        'specialists': specialists,
        'specialties': SpecialistProfile.SPECIALTY_CHOICES,
        'selected_specialty': specialty
    })

def specialist_detail(request, pk):
    specialist = get_object_or_404(SpecialistProfile, pk=pk)
    if request.method == 'POST':
        if request.user.is_authenticated and request.user.role == 'farmer':
            if not specialist.is_verified:
                messages.error(request, "You can only book appointments with verified specialists.")
                return redirect('specialist_detail', pk=pk)
            form = AppointmentBookingForm(request.POST, specialist=specialist)
            if form.is_valid():
                appointment = form.save(commit=False)
                appointment.farmer = request.user
                appointment.specialist = specialist
                appointment.save()
                
                # Mark slot as booked
                if appointment.slot:
                    appointment.slot.is_booked = True
                    appointment.slot.save()
                    
                messages.success(request, "Appointment requested successfully!")
                return redirect('dashboard')
        else:
            messages.error(request, "Only farmers can book appointments.")
            return redirect('login')
    else:
        form = AppointmentBookingForm(specialist=specialist) if request.user.is_authenticated and request.user.role == 'farmer' and specialist.is_verified else None

    return render(request, 'advisories/specialist_detail.html', {
        'specialist': specialist,
        'form': form
    })

@login_required
def manage_schedule(request):
    if request.user.role != 'specialist':
        messages.error(request, "Only specialists can manage schedules.")
        return redirect('dashboard')
        
    profile, created = SpecialistProfile.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        if 'profile_submit' in request.POST:
            profile_form = SpecialistProfileForm(request.POST, instance=profile)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, "Profile updated successfully.")
                return redirect('manage_schedule')
        elif 'slot_submit' in request.POST:
            slot_form = AvailabilitySlotForm(request.POST)
            if slot_form.is_valid():
                slot = slot_form.save(commit=False)
                slot.specialist = profile
                slot.save()
                messages.success(request, "Availability slot added.")
                return redirect('manage_schedule')
    else:
        profile_form = SpecialistProfileForm(instance=profile)
        slot_form = AvailabilitySlotForm()
        
    slots = profile.slots.all()
    
    return render(request, 'advisories/manage_schedule.html', {
        'profile_form': profile_form,
        'slot_form': slot_form,
        'slots': slots,
        'profile': profile
    })

@login_required
def manage_appointments(request):
    if not (request.user.is_superuser or request.user.role == 'admin'):
        return redirect('dashboard')
    appointments = Appointment.objects.order_by('-created_at')
    return render(request, 'advisories/manage_appointments.html', {'appointments': appointments})

@login_required
def update_appointment_status_admin(request, pk, status):
    if not (request.user.is_superuser or request.user.role == 'admin'):
        return redirect('dashboard')
    appointment = get_object_or_404(Appointment, pk=pk)
    if status in dict(Appointment.STATUS_CHOICES):
        appointment.status = status
        appointment.save()
        if status == 'completed':
            Notification.objects.create(
                user=appointment.farmer,
                message=f'Your consultation with {appointment.specialist.user.full_name or appointment.specialist.user.username} is complete. Please proceed to payment.',
                type='payment',
            )
    return redirect('manage_appointments')

@login_required
def delete_appointment(request, pk):
    if not (request.user.is_superuser or request.user.role == 'admin'):
        return redirect('dashboard')
    appointment = get_object_or_404(Appointment, pk=pk)
    if request.method == 'POST':
        appointment.delete()
        return redirect('manage_appointments')
    return render(request, 'advisories/appointment_confirm_delete.html', {'appointment': appointment})

@login_required
def update_appointment_status(request, pk, status):
    if request.user.role != 'specialist':
        return redirect('dashboard')
        
    appointment = get_object_or_404(Appointment, pk=pk, specialist__user=request.user)
    if status in dict(Appointment.STATUS_CHOICES):
        appointment.status = status
        appointment.save()
        if status == 'completed':
            Notification.objects.create(
                user=appointment.farmer,
                message=f'Your consultation with {appointment.specialist.user.full_name or appointment.specialist.user.username} is complete. Please proceed to payment.',
                type='payment',
            )
        messages.success(request, f"Appointment status updated to {status}.")
        
    return redirect('dashboard')
