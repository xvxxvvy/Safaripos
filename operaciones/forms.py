from django import forms
from .models import CajaCajero

class AperturaCajaForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['punto_venta'].queryset = self.fields['punto_venta'].queryset.filter(activo=True)

    class Meta:
        model = CajaCajero
        fields = ['punto_venta', 'monto_inicial']
        widgets = {
            'punto_venta': forms.Select(attrs={'class': 'form-select form-select-lg'}),
            'monto_inicial': forms.NumberInput(attrs={'class': 'form-control form-control-lg', 'placeholder': 'Ej: 50000'}),
        }