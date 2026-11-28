from django import forms
from django.core.exceptions import ValidationError

from .models import User


class SignupForm(forms.Form):
    name = forms.CharField(label="Nome", max_length=120, error_messages={"required": "Informe o seu nome"})
    email = forms.EmailField(
        label="E-mail",
        error_messages={"required": "Informe um e-mail válido", "invalid": "Informe um e-mail válido"}
    )
    password = forms.CharField(
        label="Senha",
        strip=False,
        widget=forms.PasswordInput,
        error_messages={"required": "A senha deve ter ao menos 8 caracteres"},
    )

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise ValidationError("Informe o seu nome")
        return name

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Este e-mail já está cadastrado")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        if len(password) < 8:
            raise ValidationError("A senha deve ter ao menos 8 caracteres")
        return password


class LoginForm(forms.Form):
    email = forms.CharField()
    password = forms.CharField(strip=False, widget=forms.PasswordInput)
