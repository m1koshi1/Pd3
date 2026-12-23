"""Формы регистрации и входа (рисунок 17, функции 1–2 ТЗ)."""
from django import forms
from django.contrib.auth import authenticate, password_validation

from .models import User, normalize_phone

PHONE_ATTRS = {'placeholder': '+7 (900) 000-00-00', 'inputmode': 'tel', 'autocomplete': 'tel'}


class PhoneField(forms.CharField):
    """Поле телефона: принимает «8 900 ...», «+7 (900) ...» и приводит к +7XXXXXXXXXX."""

    def clean(self, value):
        value = normalize_phone(super().clean(value) or '')
        if not (value.startswith('+7') and len(value) == 12 and value[1:].isdigit()):
            raise forms.ValidationError('Введите номер телефона из 11 цифр')
        return value


class RegisterForm(forms.Form):
    name = forms.CharField(label='Имя', max_length=50, widget=forms.TextInput(attrs={'placeholder': 'Как к вам обращаться'}))
    phone = PhoneField(label='Номер телефона', widget=forms.TextInput(attrs=PHONE_ATTRS))
    password = forms.CharField(label='Пароль', widget=forms.PasswordInput(attrs={'placeholder': 'Не меньше 8 символов', 'autocomplete': 'new-password'}))
    password2 = forms.CharField(label='Пароль ещё раз', widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    consent = forms.BooleanField(label='Даю согласие на обработку персональных данных', required=True,
                                 error_messages={'required': 'Без согласия на обработку ПДн регистрация невозможна'})

    def clean_phone(self):
        phone = self.cleaned_data['phone']
        if User.objects.filter(phone=phone).exists():
            raise forms.ValidationError('Этот номер уже зарегистрирован. Войдите или восстановите пароль.')
        return phone

    def clean(self):
        data = super().clean()
        if data.get('password') and data.get('password') != data.get('password2'):
            self.add_error('password2', 'Пароли не совпадают')
        elif data.get('password'):
            try:
                password_validation.validate_password(data['password'], User(phone=data.get('phone', ''), name=data.get('name', '')))
            except forms.ValidationError as e:
                self.add_error('password', e)
        return data


class CodeForm(forms.Form):
    code = forms.CharField(label='Код из SMS', min_length=4, max_length=4,
                           widget=forms.TextInput(attrs={'inputmode': 'numeric', 'autocomplete': 'one-time-code', 'placeholder': '0000'}))


class LoginForm(forms.Form):
    phone = PhoneField(label='Номер телефона', widget=forms.TextInput(attrs=PHONE_ATTRS))
    password = forms.CharField(label='Пароль', widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}))

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        data = super().clean()
        if data.get('phone') and data.get('password'):
            self.user = authenticate(self.request, phone=data['phone'], password=data['password'])
            if self.user is None:
                raise forms.ValidationError('Неверный номер телефона или пароль')
        return data
