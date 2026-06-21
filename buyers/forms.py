from django import forms
from django.contrib.auth.forms import PasswordChangeForm

from users.models import User


class BuyerProfileForm(forms.ModelForm):
    county = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'list': 'county-list'}))

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone_number', 'county', 'delivery_address', 'profile_photo')
        widgets = {
            'delivery_address': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            css = 'form-select' if isinstance(widget, forms.Select) else 'form-control'
            widget.attrs.setdefault('class', css)


class BuyerNotificationPrefsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('notify_order_status', 'notify_payment', 'notify_announcements')


class BuyerReviewForm(forms.Form):
    rating = forms.IntegerField(min_value=1, max_value=5, widget=forms.HiddenInput())
    comment = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Share your experience...'}),
        required=True,
    )


class BuyerCheckoutForm(forms.Form):
    delivery_address = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
    )
    special_instructions = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Optional delivery notes'}),
    )
    phone_number = forms.CharField(max_length=20, widget=forms.TextInput(attrs={'class': 'form-control'}))


class BuyerPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')
