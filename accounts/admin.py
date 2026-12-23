from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from django import forms
from django.contrib.auth.forms import ReadOnlyPasswordHashField

from .models import Role, User


class UserCreationAdminForm(forms.ModelForm):
    """Создание пользователя в админ-панели: телефон, имя, роль и пароль."""

    password1 = forms.CharField(label='Пароль', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Пароль ещё раз', widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ['phone', 'name', 'role']

    def clean_password2(self):
        if self.cleaned_data.get('password1') != self.cleaned_data.get('password2'):
            raise forms.ValidationError('Пароли не совпадают')
        return self.cleaned_data['password2']

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()
        return user


class UserChangeAdminForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField(label='Пароль')

    class Meta:
        model = User
        fields = '__all__'


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ['name']


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ['-registered_at']
    list_display = ['phone', 'name', 'role', 'is_adult', 'status', 'registered_at']
    list_filter = ['role', 'status', 'is_adult']
    search_fields = ['phone', 'name']
    fieldsets = [
        (None, {'fields': ['phone', 'password']}),
        ('Данные', {'fields': ['name', 'role', 'is_adult', 'gizmo_id', 'consent_at', 'status', 'registered_at']}),
        ('Права', {'fields': ['is_staff', 'is_superuser', 'groups', 'user_permissions']}),
    ]
    add_fieldsets = [(None, {'classes': ['wide'], 'fields': ['phone', 'name', 'role', 'password1', 'password2']})]
    filter_horizontal = ['groups', 'user_permissions']
    add_form = UserCreationAdminForm
    form = UserChangeAdminForm
