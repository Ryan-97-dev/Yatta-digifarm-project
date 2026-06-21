from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

class CustomUserAdmin(UserAdmin):
    model = User
    fieldsets = UserAdmin.fieldsets + (
        ('Extra Fields', {'fields': ('role', 'phone_number', 'profile_photo', 'location', 'bio', 'is_verified')}),
    )

admin.site.register(User, CustomUserAdmin)
