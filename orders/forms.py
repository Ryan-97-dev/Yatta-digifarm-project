from django import forms
from django.contrib.auth import get_user_model

from .constants import STATUS_CHOICES
from .models import Order

User = get_user_model()


class OrderForm(forms.ModelForm):
    buyer = forms.ModelChoiceField(
        queryset=User.objects.filter(role='buyer'),
        label='Buyer',
        empty_label='Select buyer',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    farmer = forms.ModelChoiceField(
        queryset=User.objects.filter(role='farmer'),
        label='Farmer',
        empty_label='Select farmer',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = Order
        fields = ['buyer', 'farmer', 'total_amount', 'status']
        widgets = {
            'total_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'status': forms.Select(attrs={'class': 'form-select'}, choices=STATUS_CHOICES),
        }
