from django import forms
from .models import Device, Measurement


class MeasurementForm(forms.ModelForm):
    class Meta:
        model = Measurement
        fields = ["device", "temperature", "measured_at"]
        widgets = {
            "measured_at": forms.DateTimeInput(attrs={"type": "datetime-local"},
                                               format="%Y-%m-%dT%H:%M"),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Лише пристрої поточного користувача: чужі та нічийні (owner=NULL)
        # не показуються у списку і відхиляються, навіть якщо їхній ID надіслано вручну.
        self.fields["device"].queryset = Device.objects.filter(owner=user).order_by("serial")
