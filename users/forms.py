from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import FarmerProfile, PlatformSettings, User

class BaseStyledUserForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            css_class = 'form-select' if isinstance(widget, forms.Select) else 'form-control'
            existing_classes = widget.attrs.get('class', '')
            widget.attrs['class'] = (existing_classes + ' ' + css_class).strip()
            if not widget.attrs.get('placeholder'):
                widget.attrs['placeholder'] = field.label

class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'role', 'phone_number', 'location', 'account_status')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            css_class = 'form-select' if isinstance(widget, forms.Select) else 'form-control'
            existing_classes = widget.attrs.get('class', '')
            widget.attrs['class'] = (existing_classes + ' ' + css_class).strip()
            if not widget.attrs.get('placeholder'):
                widget.attrs['placeholder'] = field.label


class PublicUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'role', 'phone_number', 'location')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            css_class = 'form-select' if isinstance(widget, forms.Select) else 'form-control'
            existing_classes = widget.attrs.get('class', '')
            widget.attrs['class'] = (existing_classes + ' ' + css_class).strip()
            if not widget.attrs.get('placeholder'):
                widget.attrs['placeholder'] = field.label

class CustomUserForm(BaseStyledUserForm):
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'role', 'phone_number', 'location', 'profile_photo', 'is_active', 'account_status')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Remove profile_photo field for buyers
        if self.instance and self.instance.role == 'buyer':
            if 'profile_photo' in self.fields:
                del self.fields['profile_photo']

class ProfileForm(BaseStyledUserForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone_number', 'location', 'bio', 'profile_photo')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Remove profile_photo field for buyers
        if self.instance and self.instance.role == 'buyer':
            if 'profile_photo' in self.fields:
                del self.fields['profile_photo']

class PlatformSettingsForm(forms.ModelForm):
    class Meta:
        model = PlatformSettings
        fields = (
            'product_commission_rate',
            'consultation_commission_rate',
            'require_farmer_id_verification',
            'require_specialist_qualification',
        )
        widgets = {
            'product_commission_rate': forms.NumberInput(attrs={'step': '0.1'}),
            'consultation_commission_rate': forms.NumberInput(attrs={'step': '0.1'}),
        }

class FarmerProfileForm(BaseStyledUserForm):
    class Meta:
        model = FarmerProfile
        fields = ('farm_name', 'county')
