from decimal import Decimal, InvalidOperation

from django import forms
from django.utils import timezone

from .services import MSG_CAPACITY, MSG_PRICE

REQUIRED = "Este campo é obrigatório"


class EventForm(forms.Form):
    name = forms.CharField(label="Nome", max_length=160, error_messages={"required": REQUIRED})
    starts_at = forms.DateTimeField(
        label="Início",
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        error_messages={"required": REQUIRED, "invalid": "Informe uma data e hora válidas"},
    )
    location = forms.CharField(label="Local", max_length=200, error_messages={"required": REQUIRED})
    capacity = forms.CharField(label="Lotação", error_messages={"required": REQUIRED})
    price = forms.CharField(label="Preço (R$)", error_messages={"required": REQUIRED})

    @classmethod
    def from_event(cls, event):
        reais, cents = divmod(event.price_cents, 100)
        return cls(
            initial={
                "name": event.name,
                "starts_at": timezone.localtime(event.starts_at).strftime("%Y-%m-%dT%H:%M"),
                "location": event.location,
                "capacity": event.capacity,
                "price": f"{reais},{cents:02d}",
            }
        )

    def clean_starts_at(self):
        value = self.cleaned_data["starts_at"]
        if value <= timezone.now():
            raise forms.ValidationError("A data de início deve estar no futuro")
        return value

    def clean_capacity(self):
        raw = self.cleaned_data["capacity"].strip()
        try:
            value = int(raw)
        except ValueError:
            raise forms.ValidationError(MSG_CAPACITY) from None
        if value < 1:
            raise forms.ValidationError(MSG_CAPACITY)
        return value

    def clean_price(self):
        raw = self.cleaned_data["price"].strip().replace(" ", "")
        if raw.upper().startswith("R$"):
            raw = raw[2:]
        if "," in raw:
            raw = raw.replace(".", "").replace(",", ".")
        try:
            value = Decimal(raw)
        except InvalidOperation:
            raise forms.ValidationError("Informe um preço válido") from None
        if not value.is_finite():
            raise forms.ValidationError("Informe um preço válido")
        if value <= 0:
            raise forms.ValidationError(MSG_PRICE)
        if value != value.quantize(Decimal("0.01")):
            raise forms.ValidationError("O preço deve ter no máximo 2 casas decimais")
        return int(value * 100)

    def service_data(self):
        d = self.cleaned_data
        return {
            "name": d["name"],
            "starts_at": d["starts_at"],
            "location": d["location"],
            "capacity": d["capacity"],
            "price_cents": d["price"],
        }
