from django import forms
from django.core.validators import RegexValidator

from .models import Order


class CheckoutForm(forms.ModelForm):
    checkout_key = forms.UUIDField(widget=forms.HiddenInput)
    phone = forms.CharField(
        max_length=20,
        validators=[RegexValidator(r"^\+?[0-9 ()-]{6,20}$", "Enter a phone number using digits.")],
        widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
    )

    class Meta:
        model = Order
        fields = ["full_name", "phone", "address", "city"]
        widgets = {
            "full_name": forms.TextInput(attrs={"autocomplete": "name"}),
            "address": forms.TextInput(attrs={"autocomplete": "street-address"}),
            "city": forms.TextInput(attrs={"autocomplete": "address-level2"}),
        }
